import copy
import time
from dataclasses import replace
from threading import Event
from types import SimpleNamespace

import pytest

from tankwhisperer.config import DEFAULT, ConfigStore
from tankwhisperer.measurement import Monitor, burst
from tankwhisperer.sensors.mock import MockSensor
from tankwhisperer.sensors.ultrasonic import ECHO, TRIGGER, capture
from tankwhisperer.storage import History


class Echo:
    def __init__(self, pulses=(), stuck=False):
        self.events = pulses
        self.stuck = stuck
        self.writes = []
        self.end = None

    def get_value(self, line):
        assert line == ECHO
        return int(self.stuck)

    def set_value(self, line, value):
        assert line == TRIGGER
        self.writes.append(value)
        self.end = time.monotonic_ns()

    def wait_edge_events(self, timeout):
        return bool(self.writes and self.events)

    def read_edge_events(self, max_events):
        events, self.events = self.events, ()
        return [
            SimpleNamespace(event_type=kind, timestamp_ns=self.end + offset)
            for kind, offset in events
        ]


@pytest.mark.parametrize(
    "pulses", [(), ((1, 20000),), ((2, 20000),), ((1, 9000000), (2, 10000000))]
)
def test_incomplete_echo(pulses):
    adapter = Echo(pulses)
    with pytest.raises(TimeoutError):
        capture(adapter, SimpleNamespace(ACTIVE=1, INACTIVE=0), 1, 0.003)
    assert adapter.writes == [1, 0]


def test_stuck_and_valid_echo():
    value = SimpleNamespace(ACTIVE=1, INACTIVE=0)
    with pytest.raises(TimeoutError, match="stuck"):
        capture(Echo(stuck=True), value, 1, 0.05)
    assert capture(Echo(((1, 20000), (2, 1020000))), value, 1, 0.05) == 0.001


class FastStop(Event):
    def wait(self, timeout=None):
        return self.is_set()


def test_filtering():
    stop = FastStop()
    distance, q = burst(MockSensor(), DEFAULT["sensor"], stop)
    assert distance == 750
    assert q.dispersion_mm == 8
    assert q.valid_samples == 7
    assert (
        burst(MockSensor(fail=True), DEFAULT["sensor"], stop)[1].reason
        == "sensor_timeout"
    )
    assert (
        burst(MockSensor(distance_mm=100), DEFAULT["sensor"], stop)[1].reason
        == "out_of_range"
    )
    pulses = iter([0.004, 0.004, 0.004, 0.5, 0.5, 0.5, 0.5])
    assert (
        burst(
            SimpleNamespace(pulse_seconds=lambda _: next(pulses)),
            DEFAULT["sensor"],
            stop,
        )[1].reason
        == "unstable"
    )
    stop.set()
    assert burst(MockSensor(), DEFAULT["sensor"], stop)[1].reason == "interrupted"


def configuration():
    values = copy.deepcopy(DEFAULT)
    values["tank"].update(
        full_distance_mm=300, empty_distance_mm=1500, capacity_liters=3000
    )
    return values


def await_report(monitor, predicate):
    until = time.monotonic() + 4
    while time.monotonic() < until:
        result = monitor.report()
        if predicate(result):
            return result
        time.sleep(0.025)
    pytest.fail(f"Measurement did not reach expected state: {monitor.report()}")


def test_monitor_lifecycle(tmp_path):
    store = ConfigStore(tmp_path / "config.json")
    history = History(tmp_path / "data.sqlite")
    mock = MockSensor()
    monitor = Monitor(store, history, lambda: mock)
    assert monitor.report()["status"] == "not_configured"
    config = configuration()
    assert monitor.change(config) == 1
    assert monitor.change(config, expected=0) is None
    assert monitor.change(config, expected=1) == 1
    assert monitor.report()["status"] == "initializing"
    monitor.start()
    try:
        valid = await_report(monitor, lambda report: report["valid"])
        assert valid["volume_liters"] == 1875
        with monitor.condition:
            monitor.snapshot = replace(
                monitor.snapshot, monotonic_at=time.monotonic() - 700
            )
        assert monitor.report()["status"] == "stale"
        mock.fail = True
        assert monitor.queue()
        assert not monitor.queue()
        failed = await_report(
            monitor, lambda report: report["status"] == "sensor_timeout"
        )
        assert failed["stale"] and failed["measured_at"] == valid["measured_at"]
        assert failed["volume_liters"] == 1875
        config["tank"]["capacity_liters"] = 4000
        assert monitor.change(config) == 2
        assert monitor.report()["volume_liters"] is None
    finally:
        monitor.close()
    assert not monitor.thread.is_alive()
    assert history.rows(0, int(time.time()), 100)[0]["config_revision"] == 1
    assert Monitor(store, history, lambda: mock).report()["status"] == "initializing"


def test_hardware_and_storage_failure(tmp_path):
    store = ConfigStore(tmp_path / "config.json")
    store.save(configuration(), 1)
    blocked = tmp_path / "blocked"
    blocked.write_text("file")
    history = History(blocked / "data.sqlite")

    def fail():
        raise OSError("private detail")

    monitor = Monitor(store, history, fail)
    monitor.start()
    try:
        reading = await_report(monitor, lambda data: data["status"] == "hardware_error")
        assert reading["volume_liters"] is None and not reading["stale"]
        monitor.sensor_factory = MockSensor
        monitor.queue()
        await_report(monitor, lambda data: data["valid"])
        assert monitor.storage_error
        assert "private detail" not in str(monitor.messages)
    finally:
        monitor.close()


def test_live_echoes_do_not_replace_normal_readings(tmp_path):
    store = ConfigStore(tmp_path / "config.json")
    store.save(configuration(), 1)
    history = History(tmp_path / "data.sqlite")
    mock = MockSensor()
    monitor = Monitor(store, history, lambda: mock)

    def wait_for_echo(status, level_status=None):
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            reading = monitor.request_live_reading()
            if (
                reading
                and reading["status"] == status
                and reading["level_status"] == level_status
            ):
                return reading
            time.sleep(0.02)
        pytest.fail(f"Expected a live reading with status {status}.")

    monitor.start()
    try:
        await_report(monitor, lambda report: report["valid"])
        snapshot = monitor.snapshot
        live = wait_for_echo("ok", "ok")
        assert live["distance_mm"] == 746
        assert live["fill_percent"] == pytest.approx((1500 - 746) / 12)
        assert live["volume_liters"] == pytest.approx((1500 - 746) * 2.5)
        mock.fail = True
        failed = wait_for_echo("sensor_timeout")
        assert (
            failed["distance_mm"]
            is failed["fill_percent"]
            is failed["volume_liters"]
            is None
        )
        assert monitor.snapshot is snapshot
        assert len(history.rows(0, int(time.time()) + 1, 100)) == 1
        assert monitor.queue()
        await_report(monitor, lambda report: report["status"] == "sensor_timeout")
        mock.fail = False
        config = configuration()
        config["tank"]["full_distance_mm"] = 850
        assert monitor.change(config) == 2
        outside = wait_for_echo("ok", "out_of_range")
        assert outside["distance_mm"] is not None
        assert outside["fill_percent"] is outside["volume_liters"] is None
        assert monitor.change(DEFAULT) == 3
        assert wait_for_echo("ok", "not_configured")["fill_percent"] is None
    finally:
        monitor.close()

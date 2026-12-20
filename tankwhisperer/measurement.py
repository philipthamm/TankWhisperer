import copy
import math
import sqlite3
import time
from collections import Counter, deque
from dataclasses import asdict, dataclass
from statistics import median
from threading import Condition, Event, Thread

from .events import EVENT_INTERVAL, EventDetector
from .sensors.base import Sensor
from .storage import utc
from .tank_model import calculate


@dataclass(frozen=True)
class Quality:
    valid_samples: int = 0
    total_samples: int = 0
    clamped: bool = False
    reason: str | None = None
    dispersion_mm: float | None = None
    rejected: tuple = ()


@dataclass(frozen=True)
class Snapshot:
    status: str = "initializing"
    measured_at: str | None = None
    last_attempt_at: str | None = None
    monotonic_at: float | None = None
    distance_mm: float | None = None
    liquid_height_mm: float | None = None
    volume_liters: float | None = None
    fill_percent: float | None = None
    test_distance_mm: float | None = None
    quality: Quality = Quality()


def read_distance(sensor: Sensor, config):
    timeout = config["echo_timeout_ms"] / 1000
    try:
        pulse = sensor.pulse_seconds(timeout)
    except TimeoutError:
        return None, "sensor_timeout"
    speed = 331.3 + 0.606 * config["temperature_c"]
    distance = pulse * speed * 500
    if not (
        0 < pulse <= timeout
        and config["min_distance_mm"] <= distance <= config["max_distance_mm"]
    ):
        return None, "out_of_range"
    return distance, "ok"


def calculate_level(distance, config):
    tank = config["tank"]
    return calculate(
        distance,
        tank["full_distance_mm"],
        tank["empty_distance_mm"],
        tank["capacity_liters"],
        config["sensor"]["boundary_tolerance_mm"],
    )


def burst(sensor: Sensor, config, stop):
    readings = []
    rejected = Counter()
    count = config["samples_per_cycle"]
    for index in range(count):
        distance, status = read_distance(sensor, config)
        if distance is None:
            rejected[status] += 1
        else:
            readings.append(distance)
        if index < count - 1 and stop.wait(config["sample_spacing_ms"] / 1000):
            return None, Quality(reason="interrupted")
    enough = len(readings) >= config["min_valid_samples"]
    reason = None
    if not enough:
        reason = "unstable" if readings or len(rejected) != 1 else next(iter(rejected))
    return (
        round(median(readings), 2) if enough else None,
        Quality(
            len(readings),
            count,
            reason=reason,
            dispersion_mm=round(max(readings) - min(readings), 2) if readings else None,
            rejected=tuple(sorted(rejected.items())),
        ),
    )


class Monitor:
    def __init__(
        self,
        store,
        history,
        sensor_factory,
        demo=False,
        wall=time.time,
        events_enabled=False,
    ):
        self.store = store
        self.history = history
        self.sensor_factory = sensor_factory
        self.demo = demo
        self.events_enabled = events_enabled
        self.pending_events = deque(maxlen=64)
        self.wall = wall
        self.config, self.revision, self.config_error = store.load()
        self.snapshot = Snapshot()
        self.storage_error = None
        self.messages = deque(maxlen=12)
        self.started = time.monotonic()
        self.last_manual = -math.inf
        self.condition = Condition()
        self.stop = Event()
        self.pending = True
        self.live_pending = False
        self.live_due = -math.inf
        self.live_reading = None
        self.thread = Thread(target=self.run, name="measurement", daemon=True)

    def start(self):
        self.thread.start()

    def close(self):
        self.stop.set()
        with self.condition:
            self.condition.notify_all()
        if self.thread.ident is not None:
            self.thread.join()

    def settings(self):
        with self.condition:
            return copy.deepcopy(self.config), self.revision

    def change(self, config, expected=None):
        with self.condition:
            if expected is not None and expected != self.revision:
                return None
            if config == self.config and not self.config_error:
                return self.revision
            try:
                history_revision = self.history.latest_revision()
            except (OSError, sqlite3.Error):
                # A timestamp-derived revision avoids recycling IDs if history returns later.
                history_revision = int(self.wall() * 1_000_000)
            revision = max(self.revision, history_revision) + 1
            self.store.save(config, revision)
            self.config, self.revision, self.config_error = (
                copy.deepcopy(config),
                revision,
                None,
            )
            self.snapshot = Snapshot()
            self.live_reading = None
            self.pending = True
            self.condition.notify_all()
            return revision

    def queue(self):
        with self.condition:
            now = time.monotonic()
            if now - self.last_manual < 10:
                return False
            self.last_manual = now
            self.pending = True
            self.condition.notify_all()
            return True

    def request_live_reading(self):
        with self.condition:
            now = time.monotonic()
            if now >= self.live_due and not self.live_pending:
                self.live_pending = True
                self.condition.notify_all()
            reading = self.live_reading
            return reading if reading and now - reading["sample_id"] < 2 else None

    def report(self):
        with self.condition:
            snapshot = self.snapshot
            config = self.config
            status = snapshot.status
            if self.config_error and self.revision == 0:
                status = "hardware_error"
            elif config["tank"]["capacity_liters"] is None:
                status = "not_configured"
            age = (
                None
                if snapshot.monotonic_at is None
                else int(time.monotonic() - snapshot.monotonic_at)
            )
            if (
                status in ("ok", "demo")
                and age > 2 * config["measurement"]["interval_seconds"] + 20
            ):
                status = "stale"
            valid = status in ("ok", "demo")
            payload = asdict(snapshot)
            del payload["monotonic_at"]
            payload["quality"]["rejected"] = dict(snapshot.quality.rejected)
            return dict(
                payload,
                status=status,
                valid=valid,
                stale=age is not None and not valid,
                age_seconds=age,
                demo=self.demo,
                config_revision=self.revision,
                tank_name=config["tank"]["name"],
                capacity_liters=config["tank"]["capacity_liters"],
            )

    def acquire(self, sensor, config, previous):
        epoch = self.wall()
        timestamp = utc(epoch)
        distance, quality = burst(sensor, config["sensor"], self.stop)
        tank = config["tank"]
        if distance is not None and tank["capacity_liters"] is not None:
            try:
                result = calculate_level(distance, config)
            except ValueError:
                quality = Quality(**{**asdict(quality), "reason": "out_of_range"})
            else:
                quality = Quality(**{**asdict(quality), "clamped": result.clamped})
                return epoch, Snapshot(
                    "demo" if self.demo else "ok",
                    timestamp,
                    timestamp,
                    time.monotonic(),
                    distance,
                    result.liquid_height_mm,
                    result.volume_liters,
                    result.fill_percent,
                    distance,
                    quality,
                )
        return epoch, Snapshot(
            **{
                **vars(previous),
                "status": quality.reason or "not_configured",
                "last_attempt_at": timestamp,
                "test_distance_mm": distance,
                "quality": quality,
            }
        )

    def record(self, epoch, sample, config, revision):
        if not config["history"]["enabled"] or sample.status not in ("ok", "demo"):
            return
        try:
            self.history.add(
                epoch,
                {
                    **vars(sample),
                    **asdict(sample.quality),
                    "config_revision": revision,
                    "interval_seconds": config["measurement"]["interval_seconds"],
                },
                config["history"]["retention_days"],
            )
            self.storage_error = None
        except (OSError, sqlite3.Error):
            self.storage_error = (
                "History could not be written. Check disk space and permissions."
            )
            self.log(self.storage_error)

    def log(self, message):
        if not self.messages or self.messages[-1]["message"] != message:
            self.messages.append({"time": utc(self.wall()), "message": message})

    def run(self):
        sensor = None
        due = time.monotonic()
        next_pulse = record_due = due
        detector = None
        detector_revision = None
        try:
            while not self.stop.is_set():
                with self.condition:
                    self.condition.wait_for(
                        lambda: self.pending or self.live_pending or self.stop.is_set(),
                        timeout=max(0, due - time.monotonic()),
                    )
                    if self.stop.is_set():
                        break
                    now = time.monotonic()
                    live = not self.pending and now < due
                    if live:
                        self.live_pending = False
                        self.live_due = max(now, next_pulse) + 0.25
                    else:
                        save_sample = self.pending or now >= record_due
                        self.pending = False
                    config, revision = self.config, self.revision
                    previous = self.snapshot
                    blocked = self.config_error and not revision
                if not live:
                    interval = config["measurement"]["interval_seconds"]
                    capacity = config["tank"]["capacity_liters"]
                    monitor_events = self.events_enabled and capacity is not None
                    due = now + (
                        min(interval, EVENT_INTERVAL) if monitor_events else interval
                    )
                    if save_sample:
                        record_due = now + interval
                if live:
                    if not self.stop.wait(max(0, next_pulse - now)):
                        sensor = self.acquire_live(sensor, config, revision, blocked)
                        next_pulse = (
                            time.monotonic()
                            + config["sensor"]["sample_spacing_ms"] / 1000
                        )
                    continue
                if blocked:
                    continue
                if self.stop.wait(max(0, next_pulse - now)):
                    break
                try:
                    if sensor is None:
                        sensor = self.sensor_factory()
                    epoch, sample = self.acquire(sensor, config, previous)
                except (OSError, ValueError):
                    if sensor is not None:
                        sensor.close()
                        sensor = None
                    epoch = self.wall()
                    sample = Snapshot(
                        **{
                            **vars(previous),
                            "status": "hardware_error",
                            "test_distance_mm": None,
                            "last_attempt_at": utc(epoch),
                            "quality": Quality(
                                reason="GPIO unavailable or acquisition failed."
                            ),
                        }
                    )
                next_pulse = (
                    time.monotonic() + config["sensor"]["sample_spacing_ms"] / 1000
                )
                with self.condition:
                    if revision != self.revision or self.stop.is_set():
                        continue
                    self.snapshot = sample
                    if previous.status != sample.status:
                        self.log(f"Measurement status: {sample.status}.")
                    if monitor_events:
                        if detector is None or detector_revision != revision:
                            detector = EventDetector(capacity)
                            detector_revision = revision
                        self.record_event(
                            detector, now, epoch, sample, config, revision
                        )
                    if save_sample:
                        self.record(epoch, sample, config, revision)
        finally:
            if sensor is not None:
                sensor.close()

    def record_event(self, detector, at, epoch, sample, config, revision):
        valid = sample.status in ("ok", "demo")
        tank = config["tank"]
        span = tank["empty_distance_mm"] - tank["full_distance_mm"]
        spread = (sample.quality.dispersion_mm or 0) * tank["capacity_liters"] / span
        event = detector.observe(
            at, sample.volume_liters if valid else None, spread, sample.status
        )
        if event is not None:
            self.pending_events.append((epoch, event, revision))
            self.log(f"Tank event: {event.kind} ({event.reason}).")
        while self.pending_events:
            try:
                self.history.add_event(*self.pending_events[0])
            except (OSError, sqlite3.Error):
                self.log("Tank event could not be written to storage; will retry.")
                return
            self.pending_events.popleft()

    def acquire_live(self, sensor, config, revision, blocked):
        distance, status = None, "hardware_error"
        if not blocked:
            try:
                if sensor is None:
                    sensor = self.sensor_factory()
                distance, status = read_distance(sensor, config["sensor"])
            except (OSError, ValueError):
                if sensor is not None:
                    sensor.close()
                    sensor = None
        level = level_status = None
        if distance is not None:
            if config["tank"]["capacity_liters"] is None:
                level_status = "not_configured"
            else:
                try:
                    level = calculate_level(distance, config)
                    level_status = "ok"
                except ValueError:
                    level_status = "out_of_range"
        with self.condition:
            if revision == self.revision:
                self.live_reading = {
                    "sample_id": time.monotonic(),
                    "distance_mm": round(distance, 2) if distance is not None else None,
                    "status": status,
                    "fill_percent": level.fill_percent if level else None,
                    "volume_liters": level.volume_liters if level else None,
                    "level_status": level_status,
                }
        return sensor

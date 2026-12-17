import copy
import math
import sqlite3
import time
from collections import Counter, deque
from dataclasses import asdict, dataclass
from statistics import median
from threading import Condition, Event, Thread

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


def burst(sensor: Sensor, config, stop):
    readings = []
    rejected = Counter()
    speed = 331.3 + 0.606 * config["temperature_c"]
    count = config["samples_per_cycle"]
    timeout = config["echo_timeout_ms"] / 1000
    for index in range(count):
        try:
            pulse = sensor.pulse_seconds(timeout)
            distance = pulse * speed * 500
            if (
                not math.isfinite(distance)
                or not 0 < pulse <= timeout
                or not config["min_distance_mm"]
                <= distance
                <= config["max_distance_mm"]
            ):
                rejected["out_of_range"] += 1
            else:
                readings.append(distance)
        except TimeoutError:
            rejected["sensor_timeout"] += 1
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
    def __init__(self, store, history, sensor_factory, demo=False, wall=time.time):
        self.store = store
        self.history = history
        self.sensor_factory = sensor_factory
        self.demo = demo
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
                result = calculate(
                    distance,
                    tank["full_distance_mm"],
                    tank["empty_distance_mm"],
                    tank["capacity_liters"],
                    config["sensor"]["boundary_tolerance_mm"],
                )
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
        try:
            while not self.stop.is_set():
                with self.condition:
                    self.condition.wait_for(
                        lambda: self.pending or self.stop.is_set(),
                        timeout=max(0, due - time.monotonic()),
                    )
                    if self.stop.is_set():
                        break
                    self.pending = False
                    config, revision = self.config, self.revision
                    previous = self.snapshot
                    blocked = self.config_error and not revision
                due = time.monotonic() + config["measurement"]["interval_seconds"]
                if blocked:
                    continue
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
                with self.condition:
                    if revision != self.revision or self.stop.is_set():
                        continue
                    self.snapshot = sample
                    if previous.status != sample.status:
                        self.log(f"Measurement status: {sample.status}.")
                    self.record(epoch, sample, config, revision)
        finally:
            if sensor is not None:
                sensor.close()

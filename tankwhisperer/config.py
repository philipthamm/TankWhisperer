import json
import math
import os
import tempfile
from pathlib import Path

DEFAULT = {
    "schema_version": 1,
    "tank": {
        "name": "Liquid tank",
        "capacity_liters": None,
        "empty_distance_mm": None,
        "full_distance_mm": None,
    },
    "sensor": {
        "min_distance_mm": 250,
        "max_distance_mm": 4500,
        "temperature_c": 20,
        "samples_per_cycle": 7,
        "min_valid_samples": 4,
        "sample_spacing_ms": 100,
        "echo_timeout_ms": 60,
        "boundary_tolerance_mm": 10,
    },
    "measurement": {"interval_seconds": 300},
    "history": {"enabled": True, "retention_days": 365},
    "access": {"lan_read": False},
}
LIMITS = {
    "tank": {
        "capacity_liters": (1, 10000000),
        "empty_distance_mm": (100, 8000),
        "full_distance_mm": (0, 8000),
    },
    "sensor": {
        "min_distance_mm": (100, 7999),
        "max_distance_mm": (101, 8000),
        "temperature_c": (-30, 60),
        "samples_per_cycle": (3, 15),
        "min_valid_samples": (2, 15),
        "sample_spacing_ms": (100, 1000),
        "echo_timeout_ms": (10, 200),
        "boundary_tolerance_mm": (0, 30),
    },
    "measurement": {"interval_seconds": (10, 86400)},
    "history": {"retention_days": (1, 3650)},
}
DECIMALS = {"capacity_liters", "empty_distance_mm", "full_distance_mm", "temperature_c"}


class ConfigError(ValueError):
    def __init__(self, field, message):
        super().__init__(message)
        self.field = field


def validate(config):
    if (
        not isinstance(config, dict)
        or config.keys() != DEFAULT.keys()
        or type(config["schema_version"]) is not int
        or config["schema_version"] != 1
    ):
        raise ConfigError("schema_version", "Expected configuration schema version 1.")
    for section, defaults in DEFAULT.items():
        if section == "schema_version":
            continue
        values = config[section]
        if not isinstance(values, dict) or values.keys() != defaults.keys():
            raise ConfigError(section, "Unexpected or missing settings.")
        for name, value in values.items():
            field = f"{section}.{name}"
            if name in LIMITS.get(section, {}):
                if section == "tank" and value is None:
                    continue
                low, high = LIMITS[section][name]
                types = (int, float) if name in DECIMALS else (int,)
                if (
                    type(value) not in types
                    or not low <= value <= high
                    or not math.isfinite(value)
                ):
                    raise ConfigError(field, f"Enter a number from {low} to {high}.")
            elif name == "name":
                if not isinstance(value, str) or not value.strip() or len(value) > 80:
                    raise ConfigError(field, "Enter a tank name of 1–80 characters.")
            elif type(value) is not bool:
                raise ConfigError(field, "Expected a boolean.")
    tank = config["tank"]
    sensor = config["sensor"]
    full, empty, capacity = (
        tank[k] for k in ("full_distance_mm", "empty_distance_mm", "capacity_liters")
    )
    minimum, maximum = sensor["min_distance_mm"], sensor["max_distance_mm"]
    if maximum - minimum < 20:
        raise ConfigError(
            "sensor.max_distance_mm", "The sensor range must span at least 20 mm."
        )
    if any(value is not None for value in (full, empty, capacity)):
        if full is None or full > maximum:
            raise ConfigError(
                "tank.full_distance_mm",
                "Enter a full reference at or below the maximum sensor distance.",
            )
        if empty is None or not minimum <= empty <= maximum or empty - full < 20:
            raise ConfigError(
                "tank.empty_distance_mm",
                "The empty reference must be at least 20 mm beyond full and inside the sensor range.",
            )
        if capacity is None:
            raise ConfigError("tank.capacity_liters", "Enter the calibrated capacity.")
    if sensor["min_valid_samples"] > sensor["samples_per_cycle"]:
        raise ConfigError(
            "sensor.min_valid_samples", "This count cannot exceed the burst size."
        )
    if sensor["echo_timeout_ms"] <= 2 * maximum / (
        331.3 + 0.606 * sensor["temperature_c"]
    ):
        raise ConfigError(
            "sensor.echo_timeout_ms",
            "Increase the timeout to cover the configured sensor range.",
        )
    return config


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(value, stream, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
        fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        Path(temp).unlink(missing_ok=True)


class ConfigStore:
    def __init__(self, path):
        self.path = Path(path)
        self.backup = self.path.with_suffix(".bak")

    def load(self):
        for path in (self.path, self.backup):
            try:
                payload = json.loads(path.read_text())
                revision = payload["revision"]
                if type(revision) is not int or revision < 1:
                    raise ValueError("Invalid revision.")
                note = (
                    "Configuration recovered from backup."
                    if path == self.backup
                    else None
                )
                return validate(payload["config"]), revision, note
            except (OSError, ValueError, KeyError, TypeError):
                continue
        if not self.path.exists() and not self.backup.exists():
            return json.loads(json.dumps(DEFAULT)), 0, None
        return (
            json.loads(json.dumps(DEFAULT)),
            0,
            "Configuration unreadable. Review and save settings.",
        )

    def save(self, config, revision):
        validate(config)
        current, previous, note = self.load()
        if previous and note is None:
            atomic_json(self.backup, {"config": current, "revision": previous})
        atomic_json(self.path, {"config": config, "revision": revision})

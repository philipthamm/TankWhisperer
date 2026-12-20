import copy
import json

import pytest

from tankwhisperer.config import DEFAULT, ConfigError, ConfigStore, validate
from tankwhisperer.tank_model import calculate


@pytest.mark.parametrize(
    ("distance", "volume"), [(1500, 0), (300, 3000), (900, 1500), (750, 1875)]
)
def test_volume(distance, volume):
    result = calculate(distance, 300, 1500, 3000)
    assert result.volume_liters == volume
    assert result.fill_percent == volume / 30


def test_boundaries():
    assert calculate(1505, 300, 1500, 250, 10).clamped
    assert calculate(295, 300, 1500, 250, 10).volume_liters == 250
    for args in [
        (200, 300, 1500, 250),
        (300, 350, 350, 250),
        (float("nan"), 300, 1500, 250),
    ]:
        with pytest.raises(ValueError):
            calculate(*args)


@pytest.mark.parametrize(
    ("section", "key", "value"),
    [
        ("tank", "name", ""),
        ("tank", "capacity_liters", float("inf")),
        ("tank", "capacity_liters", True),
        ("tank", "full_distance_mm", -1),
        ("tank", "capacity_liters", 3000),
        ("sensor", "max_distance_mm", 251),
        ("sensor", "min_valid_samples", 15),
        ("sensor", "echo_timeout_ms", 10),
        ("history", "enabled", 1),
        ("measurement", "other", 1),
    ],
)
def test_config_validation(section, key, value):
    values = copy.deepcopy(DEFAULT)
    values[section][key] = value
    with pytest.raises(ConfigError):
        validate(values)


def test_empty_span():
    values = copy.deepcopy(DEFAULT)
    values["tank"].update(full_distance_mm=100, empty_distance_mm=225)
    with pytest.raises(ConfigError, match="inside the sensor range"):
        validate(values)
    values["tank"].update(full_distance_mm=300, empty_distance_mm=310)
    with pytest.raises(ConfigError, match="20 mm"):
        validate(values)
    values["tank"]["empty_distance_mm"] = 1500
    with pytest.raises(ConfigError, match="capacity"):
        validate(values)
    with pytest.raises(ConfigError, match="schema"):
        validate({"schema_version": 2})


def test_store_backup_and_recovery(tmp_path):
    store = ConfigStore(tmp_path / "conf.json")
    assert store.load() == (DEFAULT, 0, None)
    store.save(DEFAULT, 1)
    updated = copy.deepcopy(DEFAULT)
    updated["tank"]["name"] = "Example"
    store.save(updated, 2)
    assert store.load() == (updated, 2, None)
    assert store.path.stat().st_mode & 0o777 == 0o600
    store.path.write_text("broken")
    assert store.load() == (DEFAULT, 1, "Configuration recovered from backup.")
    store.backup.write_text(json.dumps({"config": DEFAULT, "revision": False}))
    assert store.load()[1:] == (
        0,
        "Configuration unreadable. Review and save settings.",
    )

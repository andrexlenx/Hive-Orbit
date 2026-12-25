"""Every parameter is declared once, with its limits, and nothing gets in without a check."""
import pytest

from hive_orbit.settings import InvalidSetting, Settings, describe, differences, list_scenarios, load_settings, read_scenario
from hive_orbit.settings.fields import changed


def test_every_default_is_a_valid_value():
    values = {p["path"]: p["value"] for p in describe(Settings())}
    assert changed(Settings(), values) == Settings()
    assert len(values) == len(describe(Settings()))


@pytest.mark.parametrize("name", list_scenarios())
def test_the_file_of_a_world_only_changes_what_differs(name):
    in_file = read_scenario(name).get("settings", {})
    assert differences(load_settings(name), Settings()) == in_file


def test_changes_go_over_the_file_of_the_world():
    settings = load_settings("planetary", {"ships.miner.energy_capacity": 7, "stations.costs.miner.metal": 2})
    assert settings.ships.miner.energy_capacity == 7 and settings.stations.costs.miner.metal == 2
    assert settings.ships.hauler.energy_capacity == 20 and settings.stations.costs.miner.silicate == 1
    assert type(settings.ships.miner.energy_capacity) is float


def test_a_list_of_numbers():
    paces = [0.5, 0.4, 0.3, 1]
    assert load_settings("base", {"behaviour.trips.paces": paces}).behaviour.trips.paces == tuple(paces)
    for wrong in ([0.5], [0.5, 0.4, 0.3, 2], 0.5):
        with pytest.raises(InvalidSetting, match="paces"):
            load_settings("base", {"behaviour.trips.paces": wrong})


@pytest.mark.parametrize(("path", "value"), [
    ("asteroids.count", 0), ("asteroids.count", 401), ("asteroids.count", 2.5), ("asteroids.count", True),
    ("mining.dig_cost", 0), ("mining.dig_rate", -1), ("mining.dig_rate", "1"), ("mining.dig_rate", float("nan")),
    ("mining.dig_rate", None), ("stations.founding", 1), ("stations.founding", "no"),
    ("mining", {}), ("mining.speed", 1), ("dig_rate", 1), ("ships.miner", 1), ("", 1),
    ("stations.first_level", 4), ("stations.last_level", 0), ("stations.founding_collectors", 0),
    ("asteroids.smallest", 3), ("asteroids.c.poorest", 0.9),  # larger than the largest, or the richest
])
def test_invalid_values_are_refused(path, value):
    with pytest.raises(InvalidSetting):
        load_settings("base", {path: value})


def test_the_first_level_is_not_above_the_last():
    with pytest.raises(InvalidSetting, match="first_level"):
        load_settings("base", {"stations.first_level": 3, "stations.last_level": 2})
    assert not load_settings("base", {"stations.first_level": 3}).stations.upgrading


def test_somebody_must_be_in_the_belt():
    with pytest.raises(InvalidSetting, match="spectral class"):
        load_settings("base", {f"asteroids.{c}.share": 0 for c in "csm"})

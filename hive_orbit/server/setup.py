"""The initial parameters of a simulation: what the setup page fills in and a saved scenario holds.

Like all that goes to the browser, errors are codes: the keys of `errors` in web/src/i18n.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from hive_orbit.physics.scenario import LEAST_SLOTS, SHIPS_PER_STATION, SLOT_PITCH, most_slots
from hive_orbit.settings import InvalidSetting, differences, list_scenarios, load_settings, read_scenario

WORLD_SCALE_RANGE = (0.5, 100.0)
HULLS = ("miner", "hauler")
STOCK = ("metal", "silicate", "energy")
MOST_STOCK = 1_000_000
LONGEST_NAME = 80


class InvalidSetup(ValueError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Setup:
    name: str  # empty: the browser shows the one of the world
    world: str  # a file of scenarios/
    seed: int
    world_scale: float
    stations: int
    ships: dict[str, int]  # by hull, shared by all the stations like the stock
    stock: dict[str, float]
    slots: int  # of the Dyson ring
    settings: dict[str, Any] = field(default_factory=dict)  # what it changes in those of the world, by path

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "world": self.world, "seed": self.seed, "worldScale": self.world_scale,
                "stations": self.stations, "ships": self.ships, "stock": self.stock, "slots": self.slots,
                "settings": self.settings}


def default_setup(world: str = "base", **changes: Any) -> Setup:
    """The one written in the scenario file. Changes that are None are ignored."""
    d = read_scenario(world)
    setup = Setup(
        name="", world=world, seed=1, world_scale=float(d["world_scale"]), stations=1,
        ships={h: sum(s["hull"] == h for s in d["ships"]) for h in HULLS},
        stock={k: float(d["stock"][k]) for k in STOCK}, slots=d["ring"]["slot_count"],
    )
    return replace(setup, **{k: v for k, v in changes.items() if v is not None})


def read_setup(d: Any) -> Setup:
    """Check what comes from the browser or from a file."""
    if not isinstance(d, dict):
        raise InvalidSetup("invalid_command")
    name, world, seed, scale, stations = (d.get(k) for k in ("name", "world", "seed", "worldScale", "stations"))
    if not isinstance(name, str) or len(name.strip()) > LONGEST_NAME:
        raise InvalidSetup("invalid_name")
    if world not in list_scenarios():
        raise InvalidSetup("unknown_scenario")
    file = read_scenario(world)
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise InvalidSetup("invalid_seed")
    low, high = WORLD_SCALE_RANGE
    if not _number(scale, max(low, file.get("min_world_scale", low)), high):
        raise InvalidSetup("invalid_world_scale")
    if type(stations) is not int or not 1 <= stations <= 1 + len(file.get("more_stations", [])):
        raise InvalidSetup("invalid_stations")
    ships, stock, slots = d.get("ships"), d.get("stock"), d.get("slots")
    if (not isinstance(ships, dict) or any(type(ships.get(h)) is not int or ships[h] < 0 for h in HULLS)
            or sum(ships[h] for h in HULLS) > SHIPS_PER_STATION * stations):
        raise InvalidSetup("invalid_ships")
    if not isinstance(stock, dict) or not all(_number(stock.get(k), 0, MOST_STOCK) for k in STOCK):
        raise InvalidSetup("invalid_stock")
    if type(slots) is not int or not LEAST_SLOTS <= slots <= most_slots(file["ring"]["radius"] * scale):
        raise InvalidSetup("invalid_slots")
    try:
        settings = differences(load_settings(world, _settings(d)), load_settings(world))
    except InvalidSetting as error:
        raise InvalidSetup("invalid_settings") from error
    return Setup(name.strip(), world, seed, scale, stations, {h: ships[h] for h in HULLS},
                 {k: stock[k] for k in STOCK}, slots, settings)


def _settings(d: dict[str, Any]) -> dict[str, Any]:
    settings = d.get("settings", {})  # scenarios saved before version 12 of the protocol have none
    if not isinstance(settings, dict):
        raise InvalidSetting("not an object")
    return settings


def describe_world(world: str) -> dict[str, Any]:
    """What the setup page needs to know of a scenario file. Lengths are at world scale 1."""
    d, asteroids = read_scenario(world), load_settings(world).asteroids
    return {
        "defaults": default_setup(world).to_dict(),
        "minWorldScale": max(d.get("min_world_scale", 0.0), WORLD_SCALE_RANGE[0]),
        "maxStations": 1 + len(d.get("more_stations", [])), "shipsPerStation": SHIPS_PER_STATION,
        "ringRadius": d["ring"]["radius"], "slotPitch": SLOT_PITCH, "minSlots": LEAST_SLOTS,
        "bodies": [
            {"name": b["name"], "kind": b["kind"], "radius": b["radius"], "parent": b.get("parent"),
             "color": b.get("data", {}).get("color"), "orbit": {"e": 0, "omega": 0, "m0": 0, **b["orbit"]} if b.get("orbit") else None}
            for b in [*d["bodies"], *d.get("more_stations", [])]
        ],
        "belts": [
            {"a": b["a"], "count": asteroids.count // len(d["belts"]),
             "radius": [asteroids.smallest, asteroids.largest], "classes": {k: c.share for k, c in asteroids.classes.items()}} for b in d["belts"]
        ],
    }


def _number(x: Any, low: float, high: float) -> bool:
    return type(x) in (int, float) and low <= x <= high  # False for NaN too

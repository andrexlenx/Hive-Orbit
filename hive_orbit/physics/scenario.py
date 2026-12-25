"""Scenario: a world ready for the engine, from the places in its JSON file and the settings.

The engine contains no radii, masses or names of celestial bodies. Adding a planet or a moon
means adding an entry to "bodies" with its "parent".

World scale
-----------
Ships and stations have fixed sizes, taken from their artwork. "world_scale"
enlarges everything else by a factor k, so k alone sets how small ships look.
Lengths grow by k, mu by k^3 and accelerations by k. With these exponents every
orbital period and every travel time in ticks stays the same, so changing k does
not require retuning the scenario. The file and the settings are written for k = 1.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from itertools import cycle
from typing import Any

import numpy as np

from hive_orbit.settings import Settings, load_settings, read_scenario
from hive_orbit.settings.asteroids import Asteroids

BODY_KINDS = ("star", "planet", "moon", "asteroid", "station", "site")  # site: where a station is about to be
FIXED_SIZE_KINDS = ("station", "site")  # built objects: their radius ignores world_scale
SLOT_PITCH = 2 * np.pi * 16 / 120  # distance between two collectors side by side in the Dyson ring
LEAST_SLOTS = 12
SHIPS_PER_STATION = 40  # that can start there: its waiting area has 48 places, and some stay free


class WorldScaleTooSmall(ValueError):
    pass


class InvalidStations(ValueError):
    pass


class InvalidFleet(ValueError):
    pass


class InvalidSlots(ValueError):
    pass


@dataclass(frozen=True)
class Orbit:
    a: float
    e: float = 0.0
    omega: float = 0.0
    m0: float = 0.0
    direction: int = 1  # 1 counter-clockwise, -1 clockwise

    def __post_init__(self) -> None:
        if self.a <= 0:
            raise ValueError(f"semi-major axis must be positive: {self.a}")
        if not 0 <= self.e < 1:
            raise ValueError(f"eccentricity outside [0, 1): {self.e}")
        if self.direction not in (1, -1):
            raise ValueError(f"direction must be 1 or -1: {self.direction}")

    def scaled(self, k: float) -> Orbit:
        return replace(self, a=self.a * k)


@dataclass(frozen=True)
class Body:
    """A body on an analytic orbit: star, planet, moon, asteroid or station."""

    name: str
    kind: str
    radius: float
    mu: float = 0.0  # G times mass; 0 = attracts nothing
    parent: str | None = None
    orbit: Orbit | None = None
    keep_out_radius: float | None = None  # routes never pass closer than this
    data: dict[str, Any] = field(default_factory=dict)  # colour, spectral class...

    def __post_init__(self) -> None:
        if self.kind not in BODY_KINDS:
            raise ValueError(f"{self.name}: unknown kind {self.kind!r}")

    def scaled(self, k: float) -> Body:
        size = 1.0 if self.kind in FIXED_SIZE_KINDS else k
        return replace(
            self,
            radius=self.radius * size,
            mu=self.mu * k**3,
            orbit=self.orbit and self.orbit.scaled(k),
            keep_out_radius=None if self.keep_out_radius is None else self.keep_out_radius * size,
        )


@dataclass(frozen=True)
class Hull:
    radius: float
    empty_mass: float
    thrust: float
    energy_capacity: float
    capacity: float = 0.0
    collector: bool = False  # goes to a slot of the Dyson ring and stays there
    founder: bool = False  # goes to an empty place and becomes a station
    landing_height: float | None = None  # of its centre above the ground; None if it cannot land

    def scaled(self, k: float) -> Hull:
        return replace(self, thrust=self.thrust * k)


# What the drawings decide, and settings cannot change
SHAPES: dict[str, dict[str, Any]] = {
    "miner": {"radius": 0.65, "landing_height": 0.55},
    "hauler": {"radius": 0.65},
    "collector": {"radius": 0.3, "collector": True},
    "founder": {"radius": 0.65, "founder": True},
}


@dataclass(frozen=True)
class InitialShip:
    """A ship in orbit around `parent` or, without an orbit, parked beside it."""

    hull: str
    parent: str
    orbit: Orbit | None = None


@dataclass(frozen=True)
class Ring:
    parent: str
    radius: float
    slot_count: int


@dataclass(frozen=True)
class Parameters:
    """The settings that the engine uses while it runs. See hive_orbit/settings for each of them."""

    communication_radius: float
    transfer_efficiency: float
    energy_per_impulse: float
    sites_per_radius: float
    collector_power: float
    isolated_yield: float
    opening_ticks: int
    gear_ticks: int

    def scaled(self, k: float) -> Parameters:
        # delta-v grows by k: dividing the unit cost keeps every energy budget unchanged
        return replace(
            self,
            communication_radius=self.communication_radius * k,
            energy_per_impulse=self.energy_per_impulse / k,
            sites_per_radius=self.sites_per_radius / k,
        )


@dataclass(frozen=True)
class Scenario:
    id: str
    world_scale: float
    min_world_scale: float  # below this the waiting area of a station would touch other bodies
    boundary: float
    bodies: tuple[Body, ...]
    hulls: dict[str, Hull]
    parameters: Parameters
    ships: tuple[InitialShip, ...] = ()
    ring: Ring | None = None
    max_stations: int = 1  # places that it has for them
    first_level: int = 1  # of the stations at the start


def _belt(d: dict[str, Any], count: int, asteroids: Asteroids, rng: np.random.Generator) -> list[Body]:
    """Generate the asteroids of a belt. Radii follow a power law."""
    a0, a1 = d["a"]
    r0, r1 = asteroids.smallest, asteroids.largest
    a = np.sqrt(rng.uniform(a0**2, a1**2, count))  # uniform density over the area
    e = rng.uniform(0, d.get("e_max", 0.0), count)
    omega, m0 = rng.uniform(0, 2 * np.pi, (2, count))
    u = rng.uniform(0, 1, count)
    radii = 1 / np.sqrt(1 / r0**2 + u * (1 / r1**2 - 1 / r0**2))
    weights = np.array([c.share for c in asteroids.classes.values()])
    classes = rng.choice(list(asteroids.classes), count, p=weights / weights.sum())
    return [
        Body(
            name=f"{d['prefix']}-{i + 1:03d}",
            kind="asteroid",
            radius=float(radii[i]),
            parent=d["parent"],
            orbit=Orbit(float(a[i]), float(e[i]), float(omega[i]), float(m0[i])),
            data={"spectral_class": str(classes[i]), "shape_seed": int(rng.integers(1 << 31))},
        )
        for i in range(count)
    ]


def _body(d: dict[str, Any]) -> Body:
    return Body(**{**d, "orbit": Orbit(**d["orbit"]) if d.get("orbit") else None})


def _deal(ships: list[dict[str, Any]], stations: list[str]) -> list[dict[str, Any]]:
    """The ships that start at the first station are dealt out to all, one kind at a time."""
    turns = {s["hull"]: cycle(stations) for s in ships}
    return [{**s, "parent": next(turns[s["hull"]])} if s["parent"] == stations[0] else s for s in ships]


def _fleet(ships: list[dict[str, Any]], station: str, wanted: dict[str, int]) -> list[dict[str, Any]]:
    """As many ships of each kind as wanted: the first ones listed, then others parked at the station."""
    left = dict(wanted)
    chosen = []
    for s in ships:
        if left.get(s["hull"], 1) > 0:
            chosen.append(s)
            if s["hull"] in left:
                left[s["hull"]] -= 1
    return chosen + [{"hull": hull, "parent": station} for hull, n in left.items() for _ in range(n)]


def most_slots(radius: float) -> int:
    """How many collectors fit side by side in a ring of this radius."""
    return int(2 * np.pi * radius / SLOT_PITCH + 1e-6)


def build_scenario(
    id: str, d: dict[str, Any], rng: np.random.Generator, world_scale: float | None = None, stations: int = 1,
    fleet: dict[str, int] | None = None, slots: int | None = None, settings: Settings | None = None,
) -> Scenario:
    s = settings or Settings()
    k = float(d.get("world_scale", 1.0) if world_scale is None else world_scale)
    if not (np.isfinite(k) and k > 0):
        raise ValueError(f"world_scale must be positive: {k}")
    smallest = float(d.get("min_world_scale", 0.0))
    if k < smallest:
        raise WorldScaleTooSmall(f"world_scale below {smallest}, the minimum for {id}: {k}")
    more = d.get("more_stations", [])
    if not 1 <= stations <= 1 + len(more):
        raise InvalidStations(f"{id} has room for 1 to {1 + len(more)} stations: {stations}")
    bodies = [_body(b) for b in [*d["bodies"], *more[:stations - 1]]]
    ships = d.get("ships", [])
    names = [b.name for b in bodies if b.kind == "station"]
    if fleet is not None:
        if min(fleet.values()) < 0 or sum(fleet.values()) > SHIPS_PER_STATION * stations:
            raise InvalidFleet(f"{stations} stations have room for {SHIPS_PER_STATION * stations} ships: {fleet}")
        ships = _fleet(ships, names[0], fleet)
    if stations > 1:
        ships = _deal(ships, names)
    belts = d["belts"]  # the same number of asteroids in each
    for i, belt in enumerate(belts):
        bodies.extend(_belt(belt, (s.asteroids.count + i) // len(belts), s.asteroids, rng))
    ring = Ring(**d["ring"]) if d.get("ring") else None
    if ring:
        ring = replace(ring, radius=ring.radius * k, slot_count=ring.slot_count if slots is None else slots)
        if slots is not None and not LEAST_SLOTS <= slots <= most_slots(ring.radius):
            raise InvalidSlots(f"the ring has room for {LEAST_SLOTS} to {most_slots(ring.radius)} slots: {slots}")
    return Scenario(
        id=id,
        world_scale=k,
        min_world_scale=smallest,
        boundary=float(d["boundary"]) * k,
        bodies=tuple(b.scaled(k) for b in bodies),
        hulls={name: Hull(**shape, **vars(s.ships[name])).scaled(k) for name, shape in SHAPES.items()},
        parameters=Parameters(
            s.ships.communication_radius, s.ships.transfer_efficiency, s.ships.energy_per_impulse,
            s.asteroids.sites_per_radius, s.ring.collector_power, s.ring.isolated_yield, s.ring.opening_ticks,
            s.ships.gear_ticks,
        ).scaled(k),
        ships=tuple(
            InitialShip(
                ship["hull"], ship["parent"], Orbit(**ship["orbit"]).scaled(k) if ship.get("orbit") else None
            )
            for ship in ships
        ),
        ring=ring,
        max_stations=1 + len(more),
        first_level=s.stations.first_level,
    )


def load_scenario(
    id: str, rng: np.random.Generator, world_scale: float | None = None, stations: int = 1,
    fleet: dict[str, int] | None = None, slots: int | None = None, settings: Settings | None = None,
) -> Scenario:
    """The world of scenarios/<id>.json, with its settings if no others are given.

    `world_scale` overrides the value in the file, and so do `fleet`, the number of ships of each
    kind, and `slots`, of the Dyson ring. `stations` is how many there are: after the first one
    they take the places listed in "more_stations".
    """
    return build_scenario(
        id, read_scenario(id), rng, world_scale, stations, fleet, slots, settings or load_settings(id))

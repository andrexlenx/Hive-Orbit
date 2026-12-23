"""Scenario: everything that describes a world, read from a JSON file.

The engine contains no radii, masses or body names. Adding a planet or a moon
means adding an entry to "bodies" with its "parent".

World scale
-----------
Ships and stations have fixed sizes, taken from their artwork. "world_scale"
enlarges everything else by a factor k, so k alone sets how small ships look.
Lengths grow by k, mu by k^3 and accelerations by k. With these exponents every
orbital period and every travel time in ticks stays the same, so changing k does
not require retuning the scenario. Values in the file are written for k = 1.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from itertools import cycle
from pathlib import Path
from typing import Any

import numpy as np

SCENARIO_DIR = Path(__file__).resolve().parent.parent / "scenarios"

BODY_KINDS = ("star", "planet", "moon", "asteroid", "station")
FIXED_SIZE_KINDS = ("station",)  # built objects: their radius ignores world_scale


class WorldScaleTooSmall(ValueError):
    pass


class InvalidStations(ValueError):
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
    capacity: float
    thrust: float
    energy_capacity: float
    collector: bool = False  # goes to a slot of the Dyson ring and stays there
    landing_height: float | None = None  # of its centre above the ground; None if it cannot land

    def scaled(self, k: float) -> Hull:
        return replace(self, thrust=self.thrust * k)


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
    communication_radius: float
    transfer_efficiency: float  # share of the energy given to a derelict that arrives
    ship_value: float  # what a recovered ship is worth, in energy
    energy_per_impulse: float = 1.0  # energy spent for each unit of mass times delta-v
    sites_per_radius: float = 1.5  # drilling sites of an asteroid, for each unit of its radius
    collector_power: float = 0.004  # energy gathered in a tick by an open collector with two neighbours
    isolated_yield: float = 0.7  # share of it that a collector gathers without neighbours
    opening_ticks: int = 120  # that a collector needs to open its panels
    gear_ticks: int = 20  # that a miner needs to put out its legs and its drill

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


def _belt(d: dict[str, Any], rng: np.random.Generator) -> list[Body]:
    """Generate the asteroids of a belt. Radii follow a power law."""
    count = int(d["count"])
    a0, a1 = d["a"]
    r0, r1 = d["radius"]
    a = np.sqrt(rng.uniform(a0**2, a1**2, count))  # uniform density over the area
    e = rng.uniform(0, d.get("e_max", 0.0), count)
    omega, m0 = rng.uniform(0, 2 * np.pi, (2, count))
    u = rng.uniform(0, 1, count)
    radii = 1 / np.sqrt(1 / r0**2 + u * (1 / r1**2 - 1 / r0**2))
    names = list(d["classes"])
    weights = np.array([d["classes"][k] for k in names], float)
    classes = rng.choice(names, count, p=weights / weights.sum())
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


def build_scenario(
    id: str, d: dict[str, Any], rng: np.random.Generator, world_scale: float | None = None, stations: int = 1
) -> Scenario:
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
    if stations > 1:
        ships = _deal(ships, [b.name for b in bodies if b.kind == "station"])
    for belt in d.get("belts", []):
        bodies.extend(_belt(belt, rng))
    ring = Ring(**d["ring"]) if d.get("ring") else None
    return Scenario(
        id=id,
        world_scale=k,
        min_world_scale=smallest,
        boundary=float(d["boundary"]) * k,
        bodies=tuple(b.scaled(k) for b in bodies),
        hulls={name: Hull(**h).scaled(k) for name, h in d["hulls"].items()},
        parameters=Parameters(**d["parameters"]).scaled(k),
        ships=tuple(
            InitialShip(
                s["hull"], s["parent"], Orbit(**s["orbit"]).scaled(k) if s.get("orbit") else None
            )
            for s in ships
        ),
        ring=ring and replace(ring, radius=ring.radius * k),
        max_stations=1 + len(more),
    )


def list_scenarios() -> list[str]:
    return sorted(p.stem for p in SCENARIO_DIR.glob("*.json"))


def load_scenario(
    id: str, rng: np.random.Generator, world_scale: float | None = None, stations: int = 1
) -> Scenario:
    """Read scenarios/<id>.json. Only listed ids are accepted.

    `world_scale` overrides the value in the file. `stations` is how many there are: after the
    first one they take the places listed in "more_stations".
    """
    if id not in list_scenarios():
        raise ValueError(f"unknown scenario: {id!r}")
    text = (SCENARIO_DIR / f"{id}.json").read_text(encoding="utf-8")
    return build_scenario(id, json.loads(text), rng, world_scale, stations)

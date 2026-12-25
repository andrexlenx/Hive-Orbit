"""The state of the world, and what every part of the engine needs to know or do about it.

Only this module knows how a ship gives up what it holds: a trip, a place, a partner.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
from numpy.typing import NDArray

from hive_orbit.physics.flight.legs import Trip
from hive_orbit.physics.places.docking import Harbor
from hive_orbit.physics.places.swarm import DysonRing
from hive_orbit.physics.space.bodies import BodySystem
from hive_orbit.physics.space.ground import Ground
from hive_orbit.physics.space.orbits import Vectors

from .scenario import Body, Scenario
from .ships import Ships, ShipStatus

GONE = (ShipStatus.LOST, ShipStatus.FOUNDED)
STILL = (ShipStatus.PARKED, ShipStatus.DOCKED)
FIXED = (*STILL, ShipStatus.INSTALLED)
GUIDED_PACE = 0.8
APART = 2.6  # from here on, two ships that were together keep clear of each other as all do


@dataclass(frozen=True)
class Event:
    tick: int
    kind: str
    ship: int
    data: dict[str, Any] = field(default_factory=dict)


class World:
    def __init__(self, scenario: Scenario) -> None:
        self.scenario = scenario
        self.tick = 0
        self.bodies = BodySystem(scenario.bodies)
        self.ground = Ground(self.bodies)
        self.ships = Ships()
        self.trips: dict[int, Trip] = {}  # by ship
        self.harbors = {i: Harbor(scenario.first_level) for i, b in enumerate(scenario.bodies) if b.kind == "station"}
        self.ring = DysonRing(scenario.ring, self.bodies) if scenario.ring else None
        self.asteroids = self._rocks()
        self.harvested = 0.0  # energy gathered by the collectors so far
        self.pending: list[Event] = []  # raised between two ticks
        # expected motion of the derelicts, by ship: whatever moves one of them must drop it
        self.drifts: dict[int, tuple[int, list[Vectors], list[Vectors]]] = {}

    def _rocks(self) -> NDArray[np.int64]:
        """Asteroids and stations: what ships can touch without being lost."""
        return np.array([i for i, b in enumerate(self.bodies.bodies) if b.mu == 0 and b.kind != "site"])

    def add_site(self, body: Body) -> int:
        """A place kept for a station that is not there yet: nothing to touch, but no route crosses it."""
        return self.bodies.add(body)

    def open_site(self, site: int) -> None:
        self.bodies.become(site, "station")
        self.harbors[site] = Harbor()
        self.asteroids = self._rocks()

    def sites(self, asteroid: int) -> int:
        """See `Engine.sites`."""
        return max(1, round(self.bodies.radius[asteroid] * self.scenario.parameters.sites_per_radius))

    def cargo(self, ship: int) -> float:
        return float(self.ships.mass[ship] - self.scenario.hulls[self.ships.hull[ship]].empty_mass)

    def hold(self, ship: int) -> float:
        """Room left for cargo."""
        return self.scenario.hulls[self.ships.hull[ship]].capacity - self.cargo(ship)

    def has_trip(self) -> NDArray[np.bool_]:
        out = np.zeros(len(self.ships), bool)
        out[list(self.trips)] = True
        return out

    def guided(self) -> NDArray[np.bool_]:
        """Ships on a reserved lane right now."""
        out = np.zeros(len(self.ships), bool)
        for i, t in self.trips.items():
            out[i] = t.guided[min(self.tick - t.start, t.duration)]
        return out

    def assisted(self) -> NDArray[np.bool_]:
        """Ships that move at the expense of somebody else right now."""
        out = np.zeros(len(self.ships), bool)
        for i, t in self.trips.items():
            out[i] = t.assisted[min(self.tick - t.start, t.duration)]
        return out

    def helper(self, ship: int) -> int:
        """Ship that is beside another one, or on its way to it. -1 if there is none."""
        found = np.flatnonzero(self.ships.partner == ship)
        return int(found[0]) if found.size else -1

    def on_asteroid(self, ship: int) -> bool:
        """Whether a ship is at rest on an asteroid, or just above it."""
        s = self.ships
        beside = s.body[ship] >= 0 and s.body[ship] not in self.harbors
        return bool(s.status[ship] == ShipStatus.PARKED and beside and ship not in self.trips)

    def company(self, ship: int) -> set[int]:
        """A ship and the ones that it can overlap, because they are together."""
        return {ship, int(self.ships.partner[ship]), self.helper(ship)} - {-1}

    def max_acc(self, ships: NDArray[np.int64]) -> NDArray[np.float64]:
        thrust = np.array([self.scenario.hulls[self.ships.hull[i]].thrust for i in ships])
        return thrust / self.ships.mass[ships]

    def guided_limit(self, ship: int) -> float:
        return GUIDED_PACE * float(self.max_acc(np.array([ship]))[0])

    def abandon(self, ship: int) -> None:
        """Forget the trip and free every place held."""
        self.trips.pop(ship, None)
        self.ships.thrust[ship] = 0.0
        self.ships.body[ship] = self.ships.partner[ship] = -1
        self.drifts.pop(ship, None)
        for harbor in self.harbors.values():
            harbor.release(ship)
        if self.ring is not None:
            self.ring.release(ship)

    def landing_height(self, ship: int, body: int) -> float | None:
        """None if the ship stops beside the body, without landing."""
        can_land = self.bodies.bodies[body].kind == "asteroid"
        return self.scenario.hulls[self.ships.hull[ship]].landing_height if can_land else None

    def rest(
        self, ship: int, status: ShipStatus, offset: Vectors, body: int = -1, partner: int = -1,
        nose: float | None = None,
    ) -> None:
        s = self.ships
        s.nose[ship] = np.arctan2(-offset[1], -offset[0]) if nose is None else nose
        s.thrust[ship] = 0.0
        s.status[ship], s.body[ship], s.partner[ship], s.offset[ship] = status, body, partner, offset

    def occupied(self, but: int) -> list[int]:
        """Asteroids with a ship beside them, or on its way there."""
        s = self.ships
        found = {int(b) for i, b in enumerate(s.body) if b >= 0 and i != but}
        found |= {t.target for i, t in self.trips.items() if t.target >= 0 and i != but}
        return sorted(found - self.harbors.keys())

    def berths(self, body: int, but: set[int]) -> dict[int, Vectors]:
        """Places that ships occupy or are heading for, in the frame of the body, by ship."""
        s = self.ships
        held = {int(i): s.offset[i] for i in np.flatnonzero((s.body == body) & (s.status == ShipStatus.PARKED))
                if i not in self.trips}
        held |= {i: t.offset for i, t in self.trips.items() if t.target == body}
        return {i: place for i, place in held.items() if i not in but}

    def room(self, ship: int, body: int) -> tuple[Vectors, bool]:
        """Places around an asteroid that a ship must keep away from, and whether there is one
        left for it. Only ships that land take a mining site. The ones beside another ship
        do not count: they stay in its shadow."""
        held = {i: p for i, p in self.berths(body, {ship}).items() if self.ships.partner[i] < 0}
        landed = sum(self.landing_height(i, body) is not None for i in held)
        free = self.landing_height(ship, body) is None or landed < self.sites(body)
        return np.array(list(held.values())).reshape(-1, 2), free

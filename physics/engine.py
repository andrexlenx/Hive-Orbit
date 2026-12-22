"""The engine: holds the tick, the bodies and the ships, and advances the world."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .bodies import BodySystem
from .guidance import Planner, Trip
from .integrator import advance
from .orbits import mean_motion, relative_state
from .scenario import Scenario
from .ships import Ships, ShipStatus

# How firmly a ship returns to its planned path (per tick squared, per tick)
POSITION_GAIN, VELOCITY_GAIN = 0.04, 0.4


@dataclass(frozen=True)
class Event:
    tick: int
    kind: str
    ship: int
    data: dict[str, Any] = field(default_factory=dict)


class Engine:
    def __init__(self, scenario: Scenario) -> None:
        self.scenario = scenario
        self.tick = 0
        self.bodies = BodySystem(scenario.bodies)
        self.planner = Planner(self.bodies)
        self.ships = Ships()
        self.trips: dict[int, Trip] = {}  # by ship
        parked = [s.parent for s in scenario.ships if s.orbit is None]
        placed: dict[str, int] = {}
        for initial in scenario.ships:
            i = self.bodies.index[initial.parent]
            if initial.orbit is None:
                k = placed.get(initial.parent, 0)
                placed[initial.parent] = k + 1
                self.add_parked_ship(initial.hull, i, 2 * np.pi * k / parked.count(initial.parent))
                continue
            o = initial.orbit
            n = o.direction * mean_motion(self.bodies.mu[i], o.a)
            p, v = relative_state(o.a, o.e, o.omega, o.m0, n, 0.0)
            c, vc = self.bodies.state(0.0, i)
            self.add_ship(initial.hull, c[0] + p, vc[0] + v)

    def add_ship(self, hull: str, pos: np.ndarray, vel: np.ndarray) -> int:
        h = self.scenario.hulls[hull]
        return self.ships.add(
            hull, np.asarray(pos, float), np.asarray(vel, float), h.empty_mass, h.radius, h.energy_capacity
        )

    def add_parked_ship(self, hull: str, body: int, angle: float) -> int:
        """Add a ship beside a body, in the direction `angle` from its centre."""
        r = self.planner.berth_distance(body, self.scenario.hulls[hull].radius)
        offset = r * np.array([np.cos(angle), np.sin(angle)])
        c, vc = self.bodies.state(float(self.tick), body)
        i = self.add_ship(hull, c[0] + offset, vc[0])
        self._park(i, body, offset)
        return i

    def estimate_trip(self, ship: int, target: int, pace: float) -> Trip | None:
        """Plan a trip without leaving: duration and energy are those of the real one.

        `pace` is the share of the thrust to use, in (0, 1]: slower trips cost less.
        None if no route exists right now.
        """
        s = self.ships
        if s.status[ship] == ShipStatus.LOST:
            return None
        hull = self.scenario.hulls[s.hull[ship]]
        return self.planner.plan(
            ship, s.pos[ship], s.vel[ship], self.tick, target,
            max_acc=hull.thrust / s.mass[ship], pace=pace, ship_radius=s.radius[ship],
            energy_rate=s.mass[ship] * self.scenario.parameters.energy_per_impulse,
            boundary=self.scenario.boundary, parked_at=int(s.body[ship]),
        )

    def go_to(self, ship: int, target: int, pace: float) -> Trip | None:
        """Leave for a body. The ship obeys even if its energy will not be enough."""
        trip = self.estimate_trip(ship, target, pace)
        if trip is not None:
            self.trips[ship] = trip
            self.ships.status[ship] = ShipStatus.IN_FLIGHT
            self.ships.body[ship] = -1
        return trip

    def step(self) -> list[Event]:
        """One tick: guide and integrate the ships, then check arrivals, impacts and boundary."""
        ships = self.ships
        events = self._guide()
        flying = np.flatnonzero(ships.status == ShipStatus.IN_FLIGHT)
        if flying.size:
            ships.pos[flying], ships.vel[flying] = advance(
                self.bodies, ships.pos[flying], ships.vel[flying], ships.thrust[flying], float(self.tick)
            )
            # the nose follows the thrust, or the motion when the engines are off
            thrusting = np.any(ships.thrust[flying] != 0, axis=1, keepdims=True)
            nose = np.where(thrusting, ships.thrust[flying], ships.vel[flying])
            ships.heading[flying] = np.arctan2(nose[:, 1], nose[:, 0])
        self.tick += 1
        parked = np.flatnonzero(ships.status == ShipStatus.PARKED)
        if parked.size:
            c, vc = self.bodies.state(float(self.tick), ships.body[parked])
            ships.pos[parked], ships.vel[parked] = c + ships.offset[parked], vc
        if flying.size:
            events += self._losses(flying)
        return events + self._arrivals()

    def _guide(self) -> list[Event]:
        """Turn the plans into thrust and spend the energy it takes."""
        if not self.trips:
            return []
        ships = self.ships
        i = np.fromiter(self.trips, int, len(self.trips))
        rows = [(t.pos[k], t.vel[k], t.acc[k]) for t in self.trips.values() for k in (self.tick - t.start,)]
        pos, vel, acc = (np.array(x) for x in zip(*rows, strict=True))
        acc = acc + POSITION_GAIN * (pos - ships.pos[i]) + VELOCITY_GAIN * (vel - ships.vel[i])
        # gravity half a tick ahead: the thrust stays constant over the whole tick
        thrust = acc - self.bodies.gravity(ships.pos[i] + ships.vel[i] / 2, self.tick + 0.5)
        size = np.linalg.norm(thrust, axis=1)
        available = np.array([self.scenario.hulls[ships.hull[k]].thrust for k in i]) / ships.mass[i]
        cost = ships.mass[i] * self.scenario.parameters.energy_per_impulse
        used = np.minimum(np.minimum(size, available), ships.energy[i] / cost)
        ships.thrust[i] = thrust * (used / np.maximum(size, 1e-30))[:, None]
        ships.energy[i] = np.maximum(ships.energy[i] - used * cost, 0.0)

        events = []
        for k in i[ships.energy[i] <= 0]:
            self._stop(int(k))
            events.append(Event(self.tick, "out_of_energy", int(k)))
        return events

    def _stop(self, ship: int) -> None:
        self.trips.pop(ship, None)
        self.ships.thrust[ship] = 0.0

    def _park(self, ship: int, body: int, offset: np.ndarray) -> None:
        self._stop(ship)
        self.ships.status[ship] = ShipStatus.PARKED
        self.ships.body[ship] = body
        self.ships.offset[ship] = offset

    def _arrivals(self) -> list[Event]:
        events = []
        for i, trip in list(self.trips.items()):
            if trip.arrival == self.tick:
                c, _ = self.bodies.state(float(self.tick), trip.target)
                self._park(i, trip.target, self.ships.pos[i] - c[0])
                events.append(Event(self.tick, "arrival", i, {"body": self.bodies.bodies[trip.target].name}))
        return events

    def _losses(self, flying: np.ndarray) -> list[Event]:
        """Ships that fell onto a body with mass or crossed the boundary."""
        ships, a = self.ships, self.bodies.attractors
        events = []
        centres, _ = self.bodies.state(float(self.tick), a)
        d = np.linalg.norm(ships.pos[flying][:, None] - centres[None], axis=-1)
        hit = d < self.bodies.radius[a]
        outside = np.linalg.norm(ships.pos[flying], axis=1) > self.scenario.boundary
        for k in np.flatnonzero(hit.any(axis=1) | outside):
            i = int(flying[k])
            self._stop(i)
            ships.status[i] = ShipStatus.LOST
            if hit[k].any():
                body = self.bodies.bodies[a[hit[k].argmax()]].name
                events.append(Event(self.tick, "impact", i, {"body": body}))
            else:
                events.append(Event(self.tick, "left_world", i))
        return events

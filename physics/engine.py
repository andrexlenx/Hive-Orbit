"""The engine: holds the tick, the bodies and the ships, and advances the world."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .bodies import BodySystem
from .integrator import advance
from .orbits import mean_motion, relative_state
from .scenario import Scenario
from .ships import Ships, ShipStatus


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
        self.ships = Ships()
        for initial in scenario.ships:
            i = self.bodies.index[initial.parent]
            o = initial.orbit
            n = o.direction * mean_motion(self.bodies.mu[i], o.a)
            p, v = relative_state(o.a, o.e, o.omega, o.m0, n, 0.0)
            c, vc = self.bodies.state(0.0, i)
            self.add_ship(initial.hull, c[0] + p, vc[0] + v)

    def add_ship(self, hull: str, pos: np.ndarray, vel: np.ndarray) -> int:
        h = self.scenario.hulls[hull]
        return self.ships.add(
            hull, np.asarray(pos, float), np.asarray(vel, float), h.empty_mass, h.radius
        )

    def step(self) -> list[Event]:
        """One tick: integrate the ships in flight, then check impacts and boundary."""
        ships = self.ships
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
        return self._losses(flying) if flying.size else []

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
            ships.status[i] = ShipStatus.LOST
            if hit[k].any():
                body = self.bodies.bodies[a[hit[k].argmax()]].name
                events.append(Event(self.tick, "impact", i, {"body": body}))
            else:
                events.append(Event(self.tick, "left_world", i))
        return events

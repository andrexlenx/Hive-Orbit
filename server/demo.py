"""Placeholder pilot: ships shuttle between the station and random asteroids.

It only shows that guidance works. The Mesa agents will replace it.
"""

from __future__ import annotations

import numpy as np

from physics import Engine
from physics.guidance import Trip
from physics.ships import ShipStatus

STOP = (30, 120)  # ticks spent at each end of a trip
RETRY = 20  # ticks before asking again for a route that does not exist now
PACES = (0.8, 0.6, 0.4, 0.3, 0.2)


class Shuttle:
    def __init__(self, engine: Engine, seed: int) -> None:
        self.engine = engine
        self.rng = np.random.default_rng([seed, 1])
        kinds = [b.kind for b in engine.scenario.bodies]
        self.station = kinds.index("station")
        self.asteroids = np.flatnonzero(np.array(kinds) == "asteroid")
        # staggered, so that they do not all leave together
        self.ready = self.rng.integers(1, STOP[1], len(engine.ships))

    def step(self) -> list[Trip]:
        """Send off the ships that are ready. Call it once per tick, before the engine."""
        e, s = self.engine, self.engine.ships
        started = []
        for i in np.flatnonzero((self.ready <= e.tick) & (s.status != ShipStatus.LOST) & (s.energy > 0)):
            i = int(i)
            if i in e.trips:
                continue
            trip = self._send(i)
            if trip is None:
                self.ready[i] = e.tick + RETRY
            else:
                self.ready[i] = trip.arrival + self.rng.integers(*STOP)
                started.append(trip)
        return started

    def _send(self, i: int) -> Trip | None:
        e, s = self.engine, self.engine.ships
        hull = e.scenario.hulls[s.hull[i]]
        target = self.station
        if s.body[i] == self.station:
            s.energy[i], s.mass[i] = s.energy_capacity[i], hull.empty_mass
            target = int(self.rng.choice(self.asteroids))
        elif s.status[i] == ShipStatus.PARKED:
            s.mass[i] = hull.empty_mass + hull.capacity
        # the fastest pace that leaves half of the battery on the way out, a little on the way back
        spare = 0.55 if target != self.station else 0.05
        for pace in PACES[int(self.rng.integers(len(PACES) - 1)):]:
            plan = e.estimate_trip(i, target, pace)
            if plan is not None and plan.energy <= s.energy[i] - spare * s.energy_capacity[i]:
                return e.go_to(i, target, pace)
        return None

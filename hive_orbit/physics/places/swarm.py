"""The Dyson ring: slots on a circular orbit around the star, one collector for each.

All slots turn at the same rate, the one of a free orbit at that radius, so the ring keeps
its shape without engines. A collector arrives folded at a gate outside the ring, above its
slot, and comes down along the radius while both turn. It opens once it is in place.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from hive_orbit.physics.flight.legs import Leg, progress
from hive_orbit.physics.scenario import Ring
from hive_orbit.physics.space.bodies import BodySystem
from hive_orbit.physics.space.orbits import Vectors, mean_motion

from .docking import FREE

GATE_HEIGHT = 3.0  # of the gate above the slot
APPROACH_HEIGHT = 1.5  # flights to the ring never come closer than this to it
DESCENT_SHARE = 0.5  # of the thrust used to come down: the rest keeps the ship turning


class DysonRing:
    """Where the slots are and who holds them. A slot is held from the moment a collector
    leaves for it."""

    def __init__(self, ring: Ring, bodies: BodySystem) -> None:
        self.bodies = bodies
        self.parent = bodies.index[ring.parent]
        self.radius = ring.radius
        self.rate = float(mean_motion(bodies.mu[self.parent], ring.radius))  # radians per tick
        self.slots = np.full(ring.slot_count, FREE)

    def angle(self, slot: int | NDArray[np.int64], t: float | NDArray[np.float64]) -> NDArray[np.float64]:
        return np.asarray(self.rate * np.asarray(t) + (np.asarray(slot) + 0.5) * 2 * np.pi / len(self.slots))

    def free(self) -> list[int]:
        return np.flatnonzero(self.slots == FREE).tolist()

    def neighbors(self, holds: NDArray[np.bool_]) -> NDArray[np.int64]:
        """How many of the two slots beside each one are among the given ones."""
        return np.roll(holds, 1).astype(np.int64) + np.roll(holds, -1)

    def release(self, ship: int) -> None:
        self.slots[self.slots == ship] = FREE

    def state(
        self, slot: int | NDArray[np.int64], t: float | NDArray[np.float64],
        height: float | NDArray[np.float64] = 0.0, climb: float | NDArray[np.float64] = 0.0,
    ) -> tuple[Vectors, Vectors]:
        """Position and velocity of points above some slots, at some times. `climb` is the
        rate at which the height changes."""
        t = np.asarray(t, float)
        th = np.atleast_1d(self.angle(slot, t))
        r = np.broadcast_to(self.radius + np.asarray(height), th.shape)[:, None]
        out = np.stack([np.cos(th), np.sin(th)], axis=1)
        side = np.stack([-out[:, 1], out[:, 0]], axis=1)
        c, vc = (x[:, 0] for x in self.bodies.state(np.atleast_1d(t), self.parent))
        rise = np.broadcast_to(np.asarray(climb, float), th.shape)[:, None]
        return c + r * out, vc + self.rate * r * side + rise * out

    def descent(self, slot: int, tick: int, max_acc: float) -> Leg:
        """From the gate to the slot. So close to the star, the panels of the collector supply
        the energy."""
        s, rate = progress(5.774 * GATE_HEIGHT, DESCENT_SHARE * max_acc)
        t = tick + np.arange(len(s), dtype=float)
        pos, vel = self.state(slot, t, GATE_HEIGHT * (1 - s), -GATE_HEIGHT * rate)
        return Leg(pos, vel, np.zeros(len(s)), guided=True, assisted=True)

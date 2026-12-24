"""What ships run into: other hulls, asteroids and stations, stars and planets, the boundary."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from hive_orbit.physics.ships import ShipStatus
from hive_orbit.physics.space.orbits import Vectors
from hive_orbit.physics.world import FIXED, GONE, Event, World

from .traffic import separate

BUMP_SPEED = 0.05  # contacts slower than this raise no event


class Contacts:
    def __init__(self, world: World) -> None:
        self.world = world
        self._touching: set[tuple[int, int]] = set()  # in the last tick: no new event for them

    def resolve(self, before: Vectors) -> list[Event]:
        """Hulls that met in the last tick push each other away. `before` is where ships were."""
        w, s = self.world, self.world.ships
        events, now = [], set()  # bodies are listed by index, ships as -1 - index
        here = np.flatnonzero(~np.isin(s.status, GONE))
        guided = w.guided()
        free = ~np.isin(s.status, FIXED) | (w.has_trip() & ~guided)
        index = np.full(len(s) + 1, -1)
        index[here] = np.arange(len(here))
        pos, vel = s.pos[here], s.vel[here]
        touched = separate(before[here], pos, vel, s.mass[here], s.radius[here],
                           (free & ~guided)[here], index[s.partner[here]])
        s.pos[here], s.vel[here] = pos, vel
        for c in touched:
            a, b = int(here[c.a]), int(here[c.b])
            w.drifts.pop(a, None), w.drifts.pop(b, None)
            now.add((a, -1 - b))
            if c.speed > BUMP_SPEED and (a, -1 - b) not in self._touching:
                events.append(Event(w.tick, "contact", a, {"other": b, "speed": c.speed}))
        events += self._ground_contacts(np.flatnonzero(free & ~guided & ~np.isin(s.status, GONE)), now)
        self._touching = now
        return events

    def _ground_contacts(self, ships: NDArray[np.int64], now: set[tuple[int, int]]) -> list[Event]:
        """Asteroids and stations push away the ships that touch them."""
        w = self.world
        s, a = w.ships, w.asteroids
        if ships.size == 0 or a.size == 0:
            return []
        c, vc = w.bodies.state(float(w.tick), a)
        d = s.pos[ships][:, None] - c[None]
        r = np.linalg.norm(d, axis=-1)
        size = w.bodies.radius[a] + s.radius[ships][:, None]
        events = []
        for k, b in np.argwhere(r < size).tolist():
            i, n = int(ships[k]), d[k, b] / max(r[k, b], 1e-9)
            speed = -float((s.vel[i] - vc[b]) @ n)
            s.pos[i] = c[b] + n * size[k, b]
            s.vel[i] += max(speed, 0.0) * n
            w.drifts.pop(i, None)
            now.add((i, int(a[b])))
            if speed > BUMP_SPEED and (i, int(a[b])) not in self._touching:
                name = w.bodies.bodies[a[b]].name
                events.append(Event(w.tick, "contact", i, {"body": name, "speed": speed}))
        return events


def losses(world: World, flying: np.ndarray) -> list[Event]:
    """Ships that fell onto a body with mass or crossed the boundary."""
    ships, a = world.ships, world.bodies.attractors
    events = []
    centres, _ = world.bodies.state(float(world.tick), a)
    d = np.linalg.norm(ships.pos[flying][:, None] - centres[None], axis=-1)
    hit = d < world.bodies.radius[a]
    outside = np.linalg.norm(ships.pos[flying], axis=1) > world.scenario.boundary
    for k in np.flatnonzero(hit.any(axis=1) | outside):
        i = int(flying[k])
        world.abandon(i)
        ships.status[i] = ShipStatus.LOST
        if hit[k].any():
            body = world.bodies.bodies[a[hit[k].argmax()]].name
            events.append(Event(world.tick, "impact", i, {"body": body}))
        else:
            events.append(Event(world.tick, "left_world", i))
    return events

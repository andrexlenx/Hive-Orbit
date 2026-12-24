"""Where one more station can go: on the inner side of the asteroid belt, or as near to it as there
is an orbit that nothing crosses. Inside the belt there is no such orbit, because the asteroids turn at different rates."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from hive_orbit.physics.scenario import Orbit
from hive_orbit.physics.space.orbits import mean_motion

from .docking import ZONE_RADIUS
from .swarm import GATE_HEIGHT

if TYPE_CHECKING:
    from hive_orbit.physics.world import World

GAP = 2.0  # units left free between the waiting area of the new station and anything else
DIRECTIONS = 72  # tried around the star


def star(world: World) -> int:
    return int(np.flatnonzero(world.bodies.parent < 0)[0])


def find_place(world: World) -> Orbit | None:
    """The place on that orbit which is now farthest from the other stations. None if no such orbit
    exists: with a small world scale the stations are too large for it."""
    bodies, centre = world.bodies, star(world)
    spans = {i: _span(world, i) for i in np.flatnonzero(bodies.parent == centre).tolist()}
    belt = [low for i, (low, _) in spans.items() if bodies.bodies[i].kind == "asteroid"]
    if not belt:
        return None
    middle = float(bodies.keep_out_radius[centre]) if world.ring is None else world.ring.radius + GATE_HEIGHT
    others = [(0.0, middle)]  # each one from its nearest to its farthest point
    fixed = []  # on an orbit of their own, which a new station can share
    for i, span in spans.items():
        if bodies.bodies[i].kind in ("station", "site"):
            fixed.append((bodies.bodies[i].orbit.a, span))
        else:
            others.append(span)
    near = ZONE_RADIUS + GAP
    a = min(belt) - near
    while True:  # inwards, past the planets and the stations that are in the way
        around = [*others, *(span for at, span in fixed if not np.isclose(at, a))]
        crossed = [low for low, high in around if low - near < a < high + near]
        if not crossed:
            break
        a = min(crossed) - near
        if a < near:
            return None
    stations = [i for i, b in enumerate(bodies.bodies) if b.kind in ("station", "site")]
    t = float(world.tick)
    angle = 2 * np.pi * np.arange(DIRECTIONS) / DIRECTIONS
    places = bodies.state(t, centre)[0][0] + a * np.stack([np.cos(angle), np.sin(angle)], axis=1)
    distance = np.linalg.norm(places[:, None] - bodies.state(t, stations)[0], axis=-1).min(axis=1)
    k = int(np.argmax(distance))
    if distance[k] < 2 * ZONE_RADIUS + GAP:
        return None
    return Orbit(float(a), m0=float((angle[k] - mean_motion(bodies.mu[centre], a) * t) % (2 * np.pi)))


def _span(world: World, i: int) -> tuple[float, float]:
    """Nearest and farthest distance from the star that a body reaches, with all that is around it."""
    o = world.bodies.bodies[i].orbit
    size = _size(world, i)
    return o.a * (1 - o.e) - size, o.a * (1 + o.e) + size


def _size(world: World, i: int) -> float:
    b = world.bodies
    own = ZONE_RADIUS if b.bodies[i].kind in ("station", "site") else float(b.keep_out_radius[i])
    around = [b.bodies[k].orbit.a * (1 + b.bodies[k].orbit.e) + _size(world, k)
              for k in np.flatnonzero(b.parent == i).tolist()]
    return max([own, *around])

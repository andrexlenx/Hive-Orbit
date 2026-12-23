"""Trip planning: from the current state of a ship to a berth beside a moving body.

The planned path x(t) is a cubic that meets the target with its same velocity,
plus one smooth bump for each obstacle to go around. Everything is known in closed
form before leaving: duration, energy and distance from every body, wherever the
bodies will be by then. The engine then makes the ship follow the plan.

A parked ship first slides around its body, until it is on the side of the target.

Bodies are sampled every GRID ticks. Between two samples the motion relative to a
body is treated as a straight segment, so nothing slips through between samples.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

import numpy as np
from numpy.typing import NDArray

from . import docking
from .bodies import BodySystem
from .geometry import apart, closest, rotate, turn_between
from .legs import Leg, arc
from .orbits import Vectors

GRID = 4  # ticks between two samples
HORIZON = 8000  # longest trip considered, in ticks
CLEARANCE = 0.2  # units left free beyond the forbidden zone
BERTH_GAP = 0.5  # units between a parked ship and its body
LANDING_GAP = 1.4  # the same for a ship about to land, or just off the ground: clear of the parked ones
THRUST_RESERVE = 0.05  # share of the thrust kept for corrections
MAX_BUMPS = 6
MAX_DETOUR = 4.0  # longest trip accepted, as a multiple of the unobstructed one
DURATION_GROWTH = 1.03
_BLOCK = 128
_COARSE = 8
# where to stop around the target, starting from the side the ship comes from
_LAUNCH_ANGLE = np.radians(30)  # how far from the direction of the target a ship may leave
_BERTH_ANGLES = np.radians([0, 45, -45, 90, -90, 135, -135, 180])


@dataclass(frozen=True)
class Target:
    """Something to stop beside: a body, or a ship that drifts."""

    states: Callable[[NDArray[np.int64]], tuple[Vectors, Vectors]]  # at ticks multiple of GRID
    distance: float  # between the centres, once arrived
    # places to stop, best first, given the side the ship comes from and the arrival tick
    places: Callable[[Vectors, int], Sequence[Vectors]]
    body: int = -1
    horizon: int = HORIZON
    closer: tuple[int, float] | None = None  # a body with another forbidden zone, and its radius
    # where the ship goes from there, on a lane, and where it then points, in the frame of the body
    final: tuple[Vectors, float] | None = None


def around(side: Vectors, distance: float, taken: Vectors, spacing: float) -> list[Vectors]:
    """Places at `distance` that keep `spacing` from the taken ones, nearest side first."""
    found = []
    for angle in _BERTH_ANGLES:
        co, si = np.cos(angle), np.sin(angle)
        o = distance * np.array([co * side[0] - si * side[1], si * side[0] + co * side[1]])
        if apart(o, taken) >= spacing:
            found.append(o)
    return found


class Ephemeris:
    """Positions of all bodies at multiples of GRID ticks, computed once and reused."""

    def __init__(self, bodies: BodySystem) -> None:
        self._bodies = bodies
        self._blocks: dict[int, Vectors] = {}

    def positions(self, start: int, stop: int) -> Vectors:
        """Samples start..stop, both included. Shape (samples, bodies, 2)."""
        first, last = start // _BLOCK, stop // _BLOCK
        for b in range(first, last + 1):
            if b not in self._blocks:
                t = GRID * np.arange(b * _BLOCK, (b + 1) * _BLOCK, dtype=float)
                self._blocks[b] = self._bodies.state(t)[0]
        joined = np.concatenate([self._blocks[b] for b in range(first, last + 1)])
        return joined[start - first * _BLOCK : stop + 1 - first * _BLOCK]

    def forget(self, start: int) -> None:
        """Drop the samples well before `start`. Not while looking for a route: every attempt
        needs again the samples from the departure on."""
        for b in [b for b in self._blocks if b < start // _BLOCK - 1]:
            del self._blocks[b]


class _Path:
    """Cubic between two states, plus bumps that vanish with their velocity at both ends."""

    def __init__(self, p: Vectors, v: Vectors, pf: Vectors, vf: Vectors, duration: float) -> None:
        self.p, self.v, self.duration = p, v, duration
        zem, zev = pf - p - v * duration, vf - v
        self.a0 = 6 * zem / duration**2 - 2 * zev / duration
        self.a1 = -6 * zem / duration**2 + 4 * zev / duration
        self.bumps: list[tuple[float, Vectors]] = []

    def with_bump(self, at: float, push: Vectors) -> _Path:
        """Same ends, but displaced by `push` at time `at`."""
        q = object.__new__(_Path)
        q.__dict__.update(self.__dict__)
        q.bumps = [*self.bumps, (at, push)]
        return q

    def _evaluate(self, t: NDArray[np.float64], order: int) -> Vectors:
        T, s = self.duration, t[:, None]
        jerk = (self.a1 - self.a0) / T
        if order == 0:
            x = self.p + s * (self.v + s * (self.a0 / 2 + s * jerk / 6))
        elif order == 1:
            x = self.v + s * (self.a0 + s * jerk / 2)
        else:
            x = self.a0 + s * jerk
        for at, push in self.bumps:
            # deflection of a beam clamped at both ends and loaded at one point
            left = s <= at
            a, b = np.where(left, at, T - at), np.where(left, T - at, at)
            u = np.where(left, s, T - s)
            if order == 0:
                w = u**2 * (3 * a * T - u * (3 * a + b)) / (2 * a**3 * b)
            elif order == 1:
                w = np.where(left, 1, -1) * 3 * u * (2 * a * T - u * (3 * a + b)) / (2 * a**3 * b)
            else:
                w = 3 * (a * T - u * (3 * a + b)) / (a**3 * b)
            x = x + w * push
        return x

    def pos(self, t: NDArray[np.float64]) -> Vectors:
        return self._evaluate(t, 0)

    def vel(self, t: NDArray[np.float64]) -> Vectors:
        return self._evaluate(t, 1)

    def acc(self, t: NDArray[np.float64]) -> Vectors:
        return self._evaluate(t, 2)


class Planner:
    def __init__(self, bodies: BodySystem) -> None:
        self.bodies = bodies
        self.ephemeris = Ephemeris(bodies)
        # ships that are only passing by stay out of the waiting area of a station
        self.zone = np.array([
            docking.ZONE_RADIUS if b.kind == "station" else r
            for b, r in zip(bodies.bodies, bodies.keep_out_radius, strict=True)
        ])

    def berth_distance(self, body: int, ship_radius: float) -> float:
        return float(self.zone[body] + ship_radius + BERTH_GAP)

    def hover_distance(self, body: int, ship_radius: float) -> float:
        """From where a ship comes down to land, and where it climbs to before it leaves."""
        return float(self.zone[body] + ship_radius + LANDING_GAP)

    def absolute(self, leg: Leg, body: int, tick: int) -> Leg:
        """From the frame of a body to the one of the world."""
        pos, vel = self.bodies.attached(leg.pos, tick + np.arange(leg.duration + 1.0), body, leg.vel)
        return replace(leg, pos=pos, vel=vel)

    def plan(
        self, p: Vectors, v: Vectors, tick: int, target: Target, max_acc: float, pace: float,
        ship_radius: float, boundary: float, start_body: int = -1, beside: Vectors | None = None,
        occupied: Sequence[int] = (),
    ) -> tuple[list[Leg], Vectors] | None:
        """Shortest way whose acceleration stays below pace * max_acc, with the place where it
        ends. None if there is none.

        `start_body` is the body beside which the ship is parked: the ship slides around it,
        without touching the other ships at the places `beside` in its frame. Bodies in `occupied`
        have ships beside them: the route passes outside of those too.
        """
        if not 0 < pace <= 1:
            raise ValueError(f"pace outside (0, 1]: {pace}")
        self.ephemeris.forget(tick // GRID)
        limit = pace * max_acc
        needed = self.zone + ship_radius + CLEARANCE
        if target.closer is not None:
            needed[target.closer[0]] = target.closer[1] + ship_radius + CLEARANCE
        passing = [b for b in occupied if b not in (start_body, target.body)]
        needed[passing] += BERTH_GAP + 2 * ship_radius
        slides = []
        if start_body >= 0:
            slides = [leg for leg, offsets in self._slides(p, v, tick, start_body, target, needed, limit)
                      if beside is None or len(beside) == 0
                      or np.linalg.norm(offsets[:, None] - beside, axis=-1).min() > 2 * ship_radius + CLEARANCE]
        for slide in [*slides, None]:
            start = (p, v, tick) if slide is None else (slide.pos[-1], slide.vel[-1], tick + slide.duration)
            cruise = self._cruise(*start, target, needed, limit, max_acc, boundary)
            if cruise is not None:
                return ([cruise[0]] if slide is None else [slide, cruise[0]]), cruise[1]
        return None

    def _straight(
        self, p: Vectors, v: Vectors, tick: int, target: Target, limit: float
    ) -> tuple[Vectors, ...]:
        """Arrival ticks that an unobstructed trip can meet, with the state of the target then
        and the side of it that faces the ship."""
        arrivals = np.arange(tick // GRID + 2, (tick + target.horizon) // GRID + 1) * GRID
        centre, speed = target.states(arrivals)
        side = p - centre
        side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-12)
        T = (arrivals - tick)[:, None].astype(float)
        zem, zev = centre + side * target.distance - p - v * T, speed - v
        peak = np.maximum(
            np.linalg.norm(6 * zem / T**2 - 2 * zev / T, axis=1),
            np.linalg.norm(-6 * zem / T**2 + 4 * zev / T, axis=1),
        )
        ok = peak <= limit
        return arrivals[ok], centre[ok], speed[ok], side[ok]

    def _slides(
        self, p: Vectors, v: Vectors, tick: int, body: int, target: Target, needed: Vectors, limit: float
    ) -> list[tuple[Leg, Vectors]]:
        """Free arcs around the body where the ship is parked, from rest to rest, shortest first.
        Each one comes with its places in the frame of the body.

        The body falls freely like the ship, so only the motion around it costs thrust.
        """
        arrivals, centre, _, _ = self._straight(p, v, tick, target, limit)
        if not len(arrivals):
            return []
        offset = p - self.bodies.state(float(tick), body)[0][0]
        ahead = centre[0] - self.bodies.state(float(arrivals[0]), body)[0][0]
        facing = float(self.bodies.facing(float(tick), body)[0])
        turn = turn_between(np.arctan2(offset[1], offset[0]), np.arctan2(ahead[1], ahead[0]))
        if abs(turn) <= _LAUNCH_ANGLE:
            return []
        way = 1.0 if turn > 0 else -1.0
        found = []
        for angle in (turn - way * _LAUNCH_ANGLE, turn - way * (2 * np.pi - _LAUNCH_ANGLE)):
            turn_leg = arc(rotate(offset, -facing), angle, 0.8 * limit, guided=False)
            leg = self.absolute(turn_leg, body, tick)
            k = np.unique(np.append(np.arange(0, leg.duration, GRID), leg.duration))
            d = leg.pos[k, None] - self.bodies.state(tick + k.astype(float))[0]
            allowed = np.minimum(needed, 0.999 * np.linalg.norm(d[0], axis=1))
            free = closest(d)[0] >= allowed
            free[body] = True
            if free.all():
                found.append((leg, turn_leg.pos))
        return found

    def _cruise(
        self, p: Vectors, v: Vectors, tick: int, target: Target,
        needed: Vectors, limit: float, max_acc: float, boundary: float,
    ) -> tuple[Leg, Vectors] | None:
        """The first flight that touches nothing, with the place where it ends."""
        arrivals, centre, speed, side = self._straight(p, v, tick, target, limit)
        now = np.linalg.norm(self.bodies.state(float(tick))[0] - p, axis=1)
        # a ship that starts inside a forbidden zone must at least not go deeper
        needed = np.minimum(needed, 0.999 * now)
        next_duration = 0.0
        for k in range(len(arrivals)):
            arrival = int(arrivals[k])
            duration = float(arrival - tick)
            if duration < next_duration:
                continue
            if duration > MAX_DETOUR * (arrivals[0] - tick):
                break
            next_duration = duration * DURATION_GROWTH
            place = self._place(arrival, target, centre[k], side[k], needed)
            if place is None:
                continue
            final = speed[k]
            if target.body >= 0:  # the place turns with the body
                rate = self.bodies.facing(float(arrival), target.body)[1]
                final = final + rate * np.array([-place[1], place[0]])
            path = _Path(p, v, centre[k] + place, final, duration)
            route = self._route(path, tick, arrival, needed, limit, max_acc, boundary)
            if route is not None:
                path, times, spent = route
                whole = np.arange(duration + 1)
                return Leg(path.pos(whole), path.vel(whole), np.interp(whole, times, spent)), place
        return None

    def _place(
        self, arrival: int, target: Target, centre: Vectors, side: Vectors, needed: Vectors
    ) -> Vectors | None:
        """First place around the target that no other body covers, or None."""
        c = self.ephemeris.positions(arrival // GRID, arrival // GRID)[0]
        others = np.arange(len(c)) != target.body
        for o in target.places(side, arrival):
            if np.all(np.linalg.norm(centre + o - c, axis=1)[others] >= needed[others]):
                return o
        return None

    def _route(
        self, path: _Path, tick: int, arrival: int, needed: Vectors,
        limit: float, max_acc: float, boundary: float,
    ) -> tuple[_Path, Vectors, Vectors] | None:
        """Bend the path around the bodies in the way. Returns it with the delta-v spent over time."""
        g0 = tick // GRID
        centres = self.ephemeris.positions(g0, arrival // GRID).copy()
        times = np.arange(g0, arrival // GRID + 1) * float(GRID) - tick
        # the first sample is moved from the grid to the moment of departure
        centres[0] += (centres[1] - centres[0]) * (-times[0] / GRID)
        times[0] = 0.0

        obstacle = self._obstacle(path, times, centres, needed, limit)
        if obstacle is None:
            sides = [path]
        else:  # both ways around the first obstacle
            sides = [self._push(path, obstacle, needed, way) for way in (1, -1)]
        found = []
        for candidate in sides:
            for _ in range(MAX_BUMPS):
                if np.linalg.norm(candidate.acc(times), axis=1).max() > limit:
                    break
                obstacle = self._obstacle(candidate, times, centres, needed, limit)
                if obstacle is None:
                    spent = self._delta_v(candidate, times, centres, max_acc)
                    inside = np.linalg.norm(candidate.pos(times), axis=1).max() < boundary
                    if spent is not None and inside:
                        found.append((candidate, times, spent))
                    break
                candidate = self._push(candidate, obstacle, needed, 1)
        return min(found, key=lambda f: f[2][-1], default=None)

    def _obstacle(
        self, path: _Path, times: Vectors, centres: Vectors, needed: Vectors, limit: float
    ) -> tuple[int, float, Vectors, Vectors] | None:
        """The body that the path enters most deeply: index, time, relative position and motion."""
        x = path.pos(times)
        # a rough pass on few samples leaves out the bodies that are surely far
        rough = np.append(np.arange(0, len(times) - 1, _COARSE), len(times) - 1)
        bend = 1.5 * limit * (_COARSE * GRID) ** 2 / 8
        near = np.flatnonzero(closest(x[rough, None] - centres[rough])[0] < needed + bend)
        if near.size == 0:
            return None
        d = x[:, None] - centres[:, near]
        r, k, u = closest(d)
        depth = (needed[near] - r) / needed[near]
        worst = int(depth.argmax())
        if depth[worst] <= 0:
            return None
        s, f = int(k[worst]), float(u[worst])
        motion = d[s + 1, worst] - d[s, worst]
        at = times[s] + f * (times[s + 1] - times[s])
        return int(near[worst]), float(at), d[s, worst] + f * motion, motion

    def _push(
        self, path: _Path, obstacle: tuple[int, float, Vectors, Vectors], needed: Vectors, way: int
    ) -> _Path:
        """Move the path sideways, out of the obstacle. way = 1 is the nearest side."""
        body, at, d, motion = obstacle
        normal = np.array([-motion[1], motion[0]]) / max(np.linalg.norm(motion), 1e-12)
        if d @ normal < 0:
            normal = -normal
        # not too close to the ends, where even a small bump would need a huge thrust
        at = min(max(at, 0.05 * path.duration), 0.95 * path.duration)
        return path.with_bump(at, way * normal * 1.05 * needed[body] - d)

    def _delta_v(self, path: _Path, times: Vectors, centres: Vectors, max_acc: float) -> Vectors | None:
        """Delta-v spent by the engines up to each time, or None if they are too weak."""
        a = self.bodies.attractors
        d = centres[:, a] - path.pos(times)[:, None]
        r2 = np.einsum("sbc,sbc->sb", d, d)
        gravity = np.einsum("sb,sbc->sc", self.bodies.mu[a] / (r2 * np.sqrt(r2)), d)
        thrust = np.linalg.norm(path.acc(times) - gravity, axis=1)
        if thrust.max() > (1 - THRUST_RESERVE) * max_acc:
            return None
        return np.append(0.0, np.cumsum((thrust[1:] + thrust[:-1]) / 2 * np.diff(times)))

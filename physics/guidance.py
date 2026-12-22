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

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .bodies import BodySystem
from .orbits import Vectors

GRID = 4  # ticks between two samples
HORIZON = 8000  # longest trip considered, in ticks
CLEARANCE = 0.2  # units left free beyond the forbidden zone
BERTH_GAP = 0.5  # units between a parked ship and its body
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
class Trip:
    """A plan. Row k of `pos` and `vel` is the state at tick start + k."""

    ship: int
    target: int
    start: int
    arrival: int
    energy: float
    offset: NDArray[np.float64]  # of the berth from the centre of the target
    pos: Vectors
    vel: Vectors
    acc: Vectors  # mean acceleration over each tick, gravity included

    @property
    def duration(self) -> int:
        return self.arrival - self.start


class Ephemeris:
    """Positions of all bodies at multiples of GRID ticks, computed once and reused."""

    def __init__(self, bodies: BodySystem) -> None:
        self._bodies = bodies
        self._blocks: dict[int, Vectors] = {}

    def positions(self, start: int, stop: int) -> Vectors:
        """Samples start..stop, both included. Shape (samples, bodies, 2)."""
        first, last = start // _BLOCK, stop // _BLOCK
        for b in [b for b in self._blocks if b < first - 1]:
            del self._blocks[b]
        for b in range(first, last + 1):
            if b not in self._blocks:
                t = GRID * np.arange(b * _BLOCK, (b + 1) * _BLOCK, dtype=float)
                self._blocks[b] = self._bodies.state(t)[0]
        joined = np.concatenate([self._blocks[b] for b in range(first, last + 1)])
        return joined[start - first * _BLOCK : stop + 1 - first * _BLOCK]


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


def _closest(d: Vectors) -> tuple[NDArray[np.float64], NDArray[np.int64], NDArray[np.float64]]:
    """Closest approach to the origin of polylines d (samples, bodies, 2).

    Returns, for each body, the distance, the segment and the fraction along it.
    """
    a, w = d[:-1], np.diff(d, axis=0)
    length2 = np.maximum(np.einsum("sbc,sbc->sb", w, w), 1e-30)
    u = np.clip(-np.einsum("sbc,sbc->sb", a, w) / length2, 0, 1)
    q = a + u[..., None] * w
    r2 = np.einsum("sbc,sbc->sb", q, q)
    k = r2.argmin(axis=0)
    b = np.arange(d.shape[1])
    return np.sqrt(r2[k, b]), k, u[k, b]


class Planner:
    def __init__(self, bodies: BodySystem) -> None:
        self.bodies = bodies
        self.ephemeris = Ephemeris(bodies)

    def berth_distance(self, target: int, ship_radius: float) -> float:
        return float(self.bodies.keep_out_radius[target] + ship_radius + BERTH_GAP)

    def plan(
        self, ship: int, p: Vectors, v: Vectors, tick: int, target: int,
        max_acc: float, pace: float, ship_radius: float, energy_rate: float, boundary: float,
        parked_at: int = -1,
    ) -> Trip | None:
        """Shortest trip whose acceleration stays below pace * max_acc. None if there is none.

        `energy_rate` is the energy spent for each unit of delta-v.
        """
        if self.bodies.mu[target] > 0:
            raise ValueError("ships can only stop beside asteroids and stations")
        if not 0 < pace <= 1:
            raise ValueError(f"pace outside (0, 1]: {pace}")
        limit = pace * max_acc
        needed = self.bodies.keep_out_radius + ship_radius + CLEARANCE
        berth = self.berth_distance(target, ship_radius)
        slides = [] if parked_at < 0 else self._slides(p, v, tick, parked_at, target, berth, needed, limit)
        for slide in [*slides, None]:
            start = (p, v, tick) if slide is None else (slide[0][-1], slide[1][-1], tick + len(slide[0]) - 1)
            leg = self._cruise(*start, target, berth, needed, limit, max_acc, boundary)
            if leg is not None:
                break
        else:
            return None
        path, arrival, offset, delta_v = leg
        whole = np.arange(path.duration + 1)
        pos, vel = path.pos(whole), path.vel(whole)
        if slide is not None:
            pos, vel = np.concatenate([slide[0][:-1], pos]), np.concatenate([slide[1][:-1], vel])
            delta_v += slide[2]
        return Trip(
            ship, target, tick, arrival, delta_v * energy_rate, offset, pos, vel, np.diff(vel, axis=0)
        )

    def _straight(
        self, p: Vectors, v: Vectors, tick: int, target: int, berth: float, limit: float
    ) -> tuple[Vectors, ...]:
        """Arrival ticks that an unobstructed trip can meet, with the state of the target then
        and the side of it that faces the ship."""
        arrivals = np.arange(tick // GRID + 2, (tick + HORIZON) // GRID + 1) * GRID
        centre, speed = (x[:, 0] for x in self.bodies.state(arrivals.astype(float), target))
        side = p - centre
        side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-12)
        T = (arrivals - tick)[:, None].astype(float)
        zem, zev = centre + side * berth - p - v * T, speed - v
        peak = np.maximum(
            np.linalg.norm(6 * zem / T**2 - 2 * zev / T, axis=1),
            np.linalg.norm(-6 * zem / T**2 + 4 * zev / T, axis=1),
        )
        ok = peak <= limit
        return arrivals[ok], centre[ok], speed[ok], side[ok]

    def _slides(
        self, p: Vectors, v: Vectors, tick: int, body: int, target: int, berth: float,
        needed: Vectors, limit: float,
    ) -> list[tuple[Vectors, Vectors, float]]:
        """Free arcs around the body where the ship is parked, from rest to rest, shortest first.

        The body falls freely like the ship, so only the motion around it costs thrust.
        """
        arrivals, centre, _, _ = self._straight(p, v, tick, target, berth, limit)
        if not len(arrivals):
            return []
        offset = p - self.bodies.state(float(tick), body)[0][0]
        ahead = centre[0] - self.bodies.state(float(arrivals[0]), body)[0][0]
        turn = np.arctan2(offset[0] * ahead[1] - offset[1] * ahead[0], offset @ ahead)
        if abs(turn) <= _LAUNCH_ANGLE:
            return []
        way = 1.0 if turn > 0 else -1.0
        r, start = np.linalg.norm(offset), np.arctan2(offset[1], offset[0])
        found = []
        for angle in (turn - way * _LAUNCH_ANGLE, turn - way * (2 * np.pi - _LAUNCH_ANGLE)):
            # smooth step s^3 (10 - 15 s + 6 s^2): its derivatives peak at 1.875 and 5.774
            effort = r * (5.774 * abs(angle) + (1.875 * angle) ** 2)
            duration = int(np.ceil(np.sqrt(effort / (0.8 * limit))))
            s = np.arange(duration + 1) / duration
            theta = start + angle * s**3 * (10 - 15 * s + 6 * s**2)
            rate = angle * 30 * s**2 * (1 - s) ** 2 / duration
            c, vc = (x[:, 0] for x in self.bodies.state(tick + np.arange(duration + 1.0), body))
            out = np.stack([np.cos(theta), np.sin(theta)], axis=1)
            around = r * rate[:, None] * np.stack([-out[:, 1], out[:, 0]], axis=1)
            pos = c + r * out

            k = np.unique(np.append(np.arange(0, duration, GRID), duration))
            d = pos[k, None] - self.bodies.state(tick + k.astype(float))[0]
            allowed = np.minimum(needed, 0.999 * np.linalg.norm(d[0], axis=1))
            free = _closest(d)[0] >= allowed
            free[body] = True
            if free.all():
                delta_v = float(np.linalg.norm(np.diff(around, axis=0), axis=1).sum())
                found.append((pos, vc + around, delta_v))
        return found

    def _cruise(
        self, p: Vectors, v: Vectors, tick: int, target: int, berth: float,
        needed: Vectors, limit: float, max_acc: float, boundary: float,
    ) -> tuple[_Path, int, Vectors, float] | None:
        """Path, arrival tick, berth and delta-v of the first trip that touches nothing."""
        arrivals, centre, speed, side = self._straight(p, v, tick, target, berth, limit)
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
            offset = self._berth(arrival, target, side[k] * berth, needed)
            if offset is None:
                continue
            path = _Path(p, v, centre[k] + offset, speed[k], duration)
            route = self._route(path, tick, arrival, needed, limit, max_acc, boundary)
            if route is not None:
                return route[0], arrival, offset, route[1]
        return None

    def _berth(self, arrival: int, target: int, offset: Vectors, needed: Vectors) -> Vectors | None:
        """First free place around the target, or None."""
        c = self.ephemeris.positions(arrival // GRID, arrival // GRID)[0]
        others = np.arange(len(c)) != target
        for angle in _BERTH_ANGLES:
            co, si = np.cos(angle), np.sin(angle)
            o = np.array([co * offset[0] - si * offset[1], si * offset[0] + co * offset[1]])
            if np.all(np.linalg.norm(c[target] + o - c, axis=1)[others] >= needed[others]):
                return o
        return None

    def _route(
        self, path: _Path, tick: int, arrival: int, needed: Vectors,
        limit: float, max_acc: float, boundary: float,
    ) -> tuple[_Path, float] | None:
        """Bend the path around the bodies in the way. Returns it with its delta-v."""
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
                    delta_v = self._delta_v(candidate, times, centres, max_acc)
                    inside = np.linalg.norm(candidate.pos(times), axis=1).max() < boundary
                    if delta_v is not None and inside:
                        found.append((candidate, delta_v))
                    break
                candidate = self._push(candidate, obstacle, needed, 1)
        return min(found, key=lambda f: f[1], default=None)

    def _obstacle(
        self, path: _Path, times: Vectors, centres: Vectors, needed: Vectors, limit: float
    ) -> tuple[int, float, Vectors, Vectors] | None:
        """The body that the path enters most deeply: index, time, relative position and motion."""
        x = path.pos(times)
        # a rough pass on few samples leaves out the bodies that are surely far
        rough = np.append(np.arange(0, len(times) - 1, _COARSE), len(times) - 1)
        bend = 1.5 * limit * (_COARSE * GRID) ** 2 / 8
        near = np.flatnonzero(_closest(x[rough, None] - centres[rough])[0] < needed + bend)
        if near.size == 0:
            return None
        d = x[:, None] - centres[:, near]
        r, k, u = _closest(d)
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

    def _delta_v(self, path: _Path, times: Vectors, centres: Vectors, max_acc: float) -> float | None:
        """Delta-v of the engines along the path, or None if they are too weak."""
        a = self.bodies.attractors
        d = centres[:, a] - path.pos(times)[:, None]
        r2 = np.einsum("sbc,sbc->sb", d, d)
        gravity = np.einsum("sb,sbc->sc", self.bodies.mu[a] / (r2 * np.sqrt(r2)), d)
        thrust = np.linalg.norm(path.acc(times) - gravity, axis=1)
        if thrust.max() > (1 - THRUST_RESERVE) * max_acc:
            return None
        return float(np.sum((thrust[1:] + thrust[:-1]) / 2 * np.diff(times)))

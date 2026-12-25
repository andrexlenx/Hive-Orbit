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
from typing import Any

import numpy as np
from numpy.typing import NDArray

from hive_orbit.physics.places import docking
from hive_orbit.physics.space.bodies import BodySystem
from hive_orbit.physics.space.geometry import apart, rotate, turn_between
from hive_orbit.physics.space.orbits import Vectors

from . import kernels
from .legs import Leg, arc

GRID = 4  # ticks between two samples
HORIZON = 8000  # longest trip considered, in ticks
CLEARANCE = 0.2  # units left free beyond the forbidden zone
BERTH_GAP = 0.5  # units between a parked ship and its body
LANDING_GAP = 1.4  # the same for a ship about to land, or just off the ground: clear of the parked ones
PASSING_GAP = 0.75  # units left free between two hulls: any less, and the one in flight is pushed aside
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
        self._first, self._count = 0, 0  # samples held: the first one, and how many
        self._samples = np.empty((HORIZON // GRID + 8 * _BLOCK, len(bodies), 2))

    def __getstate__(self) -> dict[str, Any]:
        """With the samples held, and not the room for more."""
        return {**vars(self), "_samples": self._samples[:self._count]}

    def __setstate__(self, state: dict[str, Any]) -> None:
        vars(self).update(state)
        held = self._samples
        self._samples = np.empty((max(HORIZON // GRID + 8 * _BLOCK, len(held)), *held.shape[1:]))
        self._samples[:len(held)] = held

    def positions(self, start: int, stop: int) -> Vectors:
        """Samples start..stop, both included. Shape (samples, bodies, 2). They are not a copy:
        only to be read, and before asking for others."""
        while self._first + self._count <= stop:
            if self._count + _BLOCK > len(self._samples):
                self._samples = np.concatenate([self._samples, np.empty_like(self._samples)])
            new = self._first + self._count + np.arange(_BLOCK)
            self._samples[self._count : self._count + _BLOCK] = self._bodies.state(GRID * new)[0]
            self._count += _BLOCK
        return self._samples[start - self._first : stop + 1 - self._first]

    def forget(self, start: int) -> None:
        """Drop the samples well before `start`. Not while looking for a route: every attempt
        needs again the samples from the departure on."""
        if 0 <= start - self._first < 4 * _BLOCK:
            return
        first = max(start - _BLOCK, 0)
        kept = max(self._first + self._count - first, 0) if first > self._first else 0
        self._samples[:kept] = self._samples[self._count - kept : self._count].copy()
        self._first, self._count = first, kept


class _Path:
    """Cubic between two states, plus bumps that vanish with their velocity at both ends."""

    def __init__(self, p: Vectors, v: Vectors, pf: Vectors, vf: Vectors, duration: float) -> None:
        zem, zev = pf - p - v * duration, vf - v
        a0 = 6 * zem / duration**2 - 2 * zev / duration
        a1 = -6 * zem / duration**2 + 4 * zev / duration
        self.cubic = np.array([p, v, a0 / 2, (a1 - a0) / (6 * duration)])
        self.duration = duration
        self.at, self.push = np.zeros(0), np.zeros((0, 2))  # when each bump is highest, and its top

    def pos(self, t: NDArray[np.float64]) -> Vectors:
        return kernels.evaluate(self.cubic, self.duration, self.at, self.push, t, kernels.POSITION)

    def vel(self, t: NDArray[np.float64]) -> Vectors:
        return kernels.evaluate(self.cubic, self.duration, self.at, self.push, t, kernels.VELOCITY)


class Planner:
    def __init__(self, bodies: BodySystem) -> None:
        self.bodies = bodies
        self.refresh()

    def refresh(self) -> None:
        """To be called when there is a new body."""
        self.ephemeris = Ephemeris(self.bodies)
        # ships that are only passing by stay out of the waiting area of a station, also before it is there
        self.zone = np.array([
            docking.ZONE_RADIUS if b.kind in ("station", "site") else r
            for b, r in zip(self.bodies.bodies, self.bodies.keep_out_radius, strict=True)
        ])

    def berth_distance(self, body: int, ship_radius: float) -> float:
        return float(self.zone[body] + ship_radius + BERTH_GAP)

    def hover_distance(self, body: int, ship_radius: float) -> float:
        """From where a ship comes down to land, and where it climbs to before it leaves."""
        return float(self.zone[body] + ship_radius + LANDING_GAP)

    def passing_distance(self, body: int, ship_radius: float) -> float:
        """From where a ship passes over the ones parked beside a body."""
        return self.berth_distance(body, ship_radius) + 2 * ship_radius + PASSING_GAP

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

        `start_body` is the body beside which the ship is parked: the ship slides around it and
        leaves without touching the other ships at the places `beside` in its frame. Bodies in
        `occupied` have ships beside them: the route passes outside of those too.
        """
        if not 0 < pace <= 1:
            raise ValueError(f"pace outside (0, 1]: {pace}")
        self.ephemeris.forget(tick // GRID)
        limit = pace * max_acc
        needed = self.zone + ship_radius + CLEARANCE
        if target.closer is not None:
            needed[target.closer[0]] = target.closer[1] + ship_radius + CLEARANCE
        if target.body >= 0 and target.distance == 0:
            needed[target.body] = 0.0  # an empty place: the ship goes to its centre
        passing = [b for b in occupied if b not in (start_body, target.body)]
        needed[passing] += BERTH_GAP + 2 * ship_radius
        slides = []
        if start_body >= 0:
            slides = [leg for leg, offsets in self._slides(p, v, tick, start_body, target, needed, limit)
                      if beside is None or len(beside) == 0
                      or np.linalg.norm(offsets[:, None] - beside, axis=-1).min() > 2 * ship_radius + CLEARANCE]
        crowded = (start_body >= 0 and beside is not None and len(beside) > 0
                   and self.bodies.bodies[start_body].kind != "station")  # there they wait out of the way
        for slide in [*slides, None]:
            start = (p, v, tick) if slide is None else (slide.pos[-1], slide.vel[-1], tick + slide.duration)
            cruise = self._cruise(*start, target, needed, limit, max_acc, boundary)
            if cruise is not None and not (crowded and self._too_close(
                    cruise[0], start[2], start_body, beside, 2 * ship_radius + PASSING_GAP)):
                return ([cruise[0]] if slide is None else [slide, cruise[0]]), cruise[1]
        return None

    def _too_close(self, flight: Leg, tick: int, body: int, beside: Vectors, spacing: float) -> bool:
        """Whether a flight that leaves a body passes nearer than `spacing` to the ships beside it.
        If it starts or ends nearer than that to one of them, it must at least not go nearer."""
        ticks = tick + np.arange(flight.duration + 1.0)
        centre, facing = self.bodies.state(ticks, body)[0][:, 0], self.bodies.facing(ticks, body)[0]
        d = np.linalg.norm(rotate(flight.pos - centre, -facing)[:, None] - beside, axis=-1)
        return bool(np.any(d < np.minimum(spacing, 0.999 * np.minimum(d[0], d[-1]))))

    def _straight(
        self, p: Vectors, v: Vectors, tick: int, target: Target, limit: float
    ) -> tuple[Vectors, ...]:
        """Arrival ticks that an unobstructed trip can meet, with the state of the target then
        and the side of it that faces the ship."""
        arrivals = np.arange(tick // GRID + 2, (tick + target.horizon) // GRID + 1) * GRID
        centre, speed = target.states(arrivals)
        ok, side = kernels.reachable(p, v, (arrivals - tick).astype(float), centre, speed, target.distance, limit)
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
            centres = self.bodies.state(tick + k)[0]
            start = np.linalg.norm(leg.pos[0] - centres[0], axis=1)
            if kernels.clear(leg.pos[k], centres, np.minimum(needed, 0.999 * start), body):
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
                whole = np.arange(duration + 1)
                return Leg(path.pos(whole), path.vel(whole), np.interp(whole, *route)), place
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
    ) -> tuple[Vectors, Vectors] | None:
        """Bend the path around the bodies in the way. Returns some times, with the delta-v spent
        by then, or None if there is no way or the engines are too weak."""
        g0 = tick // GRID
        centres = self.ephemeris.positions(g0, arrival // GRID)
        times = np.arange(g0, arrival // GRID + 1) * float(GRID) - tick
        # the first sample is moved from the grid to the moment of departure
        first = centres[0] + (centres[1] - centres[0]) * (-times[0] / GRID)
        times[0] = 0.0
        a = self.bodies.attractors
        path.at, path.push, spent = kernels.route(
            path.cubic, path.duration, times, first, centres, needed, limit, (1 - THRUST_RESERVE) * max_acc,
            boundary, a, self.bodies.mu[a], MAX_BUMPS, _COARSE, 1.5 * limit * (_COARSE * GRID) ** 2 / 8,
        )
        return (times, spent) if len(spent) else None

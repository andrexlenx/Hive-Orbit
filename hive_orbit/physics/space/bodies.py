"""Tree of celestial bodies: analytic positions, gravity, dominant body.

Every body orbits its parent (moon -> planet -> star). Positions are exact at any
tick, so one can ask where a target will be in the future without simulating.
Bodies attract ships but do not disturb each other.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import Any

import numpy as np
from numpy.typing import ArrayLike, NDArray

from hive_orbit.physics.scenario import Body

from .geometry import rotate
from .orbits import Vectors, mean_motion, relative_state

BLOCK = 256  # ticks whose positions are computed together
BLOCKS = 40  # how many of these are kept: more than the longest trip needs


class BodySystem:
    def __init__(self, bodies: Sequence[Body]) -> None:
        self._describe(bodies)

    def add(self, body: Body) -> int:
        """One more body, from now on. The others keep their indices and their motion."""
        self._describe((*self.bodies, body))
        return len(self) - 1

    def become(self, i: int, kind: str) -> None:
        """Change the kind of a body that stays where it is."""
        self.bodies = (*self.bodies[:i], replace(self.bodies[i], kind=kind), *self.bodies[i + 1:])

    def _describe(self, bodies: Sequence[Body]) -> None:
        self.bodies = tuple(bodies)
        self.index = {b.name: i for i, b in enumerate(self.bodies)}
        if len(self.index) != len(self.bodies):
            raise ValueError("two bodies share the same name")
        n = len(self.bodies)

        self.parent = np.full(n, -1)
        for i, b in enumerate(self.bodies):
            if (b.parent is None) != (b.orbit is None):
                raise ValueError(f"{b.name}: parent and orbit must be given together")
            if b.parent is not None:
                if b.parent not in self.index:
                    raise ValueError(f"{b.name}: unknown parent {b.parent!r}")
                self.parent[i] = self.index[b.parent]

        self.depth = np.array([self._depth(i) for i in range(n)])
        self.mu = np.array([b.mu for b in self.bodies], float)
        self.radius = np.array([b.radius for b in self.bodies], float)
        self.keep_out_radius = np.array(
            [b.radius if b.keep_out_radius is None else b.keep_out_radius for b in self.bodies], float
        )

        self._a = np.zeros(n)
        self._e = np.zeros(n)
        self._omega = np.zeros(n)
        self._m0 = np.zeros(n)
        self.mean_motion = np.zeros(n)
        self.influence_radius = np.full(n, np.inf)
        for i, b in enumerate(self.bodies):
            if b.orbit is None:
                continue
            parent_mu = self.mu[self.parent[i]]
            if parent_mu <= 0:
                raise ValueError(f"{b.name}: its parent {b.parent} has no mass")
            o = b.orbit
            self._a[i], self._e[i], self._omega[i], self._m0[i] = o.a, o.e, o.omega, o.m0
            self.mean_motion[i] = o.direction * mean_motion(parent_mu, o.a)
            # Laplace sphere of influence at periapsis; 0 for a massless body
            self.influence_radius[i] = o.a * (1 - o.e) * (b.mu / parent_mu) ** 0.4

        # asteroids turn once per orbit and keep the same side towards the star, as on the map
        self._turning = np.array([b.kind == "asteroid" for b in self.bodies])
        self.attractors = np.flatnonzero(self.mu > 0)
        self._forget()
        # deepest in the tree first: the first one that contains a point wins
        self._by_dominance = self.attractors[
            np.argsort(-self.depth[self.attractors], kind="stable")
        ]

    def _forget(self) -> None:
        """Empty the tables of what has already been computed."""
        self._recent: dict[float, Vectors] = {}
        # states of all bodies at whole ticks, computed once: tick t is in row t % (BLOCK * BLOCKS)
        self._pos, self._vel = np.empty((2, BLOCK * BLOCKS, len(self.bodies), 2))
        self._held = np.full(BLOCKS, -1)  # which block is in each place

    def __getstate__(self) -> dict[str, Any]:
        """Without the tables: they are large, and come back the same from the orbits."""
        return {k: v for k, v in vars(self).items() if k not in ("_recent", "_pos", "_vel", "_held")}

    def __setstate__(self, state: dict[str, Any]) -> None:
        vars(self).update(state)
        self._forget()

    def _depth(self, i: int) -> int:
        d, seen = 0, {i}
        while self.parent[i] >= 0:
            i = int(self.parent[i])
            if i in seen:
                raise ValueError(f"cycle of parents through {self.bodies[i].name}")
            seen.add(i)
            d += 1
        return d

    def __len__(self) -> int:
        return len(self.bodies)

    def period(self, i: int) -> float:
        n = abs(self.mean_motion[i])
        return float("inf") if n == 0 else float(2 * np.pi / n)

    def state(self, t: ArrayLike, idx: ArrayLike | None = None) -> tuple[Vectors, Vectors]:
        """Absolute position and velocity of bodies `idx` (all if None) at times `t`.

        With t of shape S and k bodies the result has shape S + (k, 2).
        """
        t = np.asarray(t, float)
        ticks = t.astype(np.int64)
        if t.size == 0 or np.any(ticks != t) or not self._hold(int(ticks.min()), int(ticks.max())):
            return self._compute(t, idx)
        rows = ticks % len(self._pos)
        if idx is not None:
            rows = rows[..., None], np.atleast_1d(np.asarray(idx, int))
        return self._pos[rows].copy(), self._vel[rows].copy()

    def _hold(self, first: int, last: int) -> bool:
        """Fill the table from tick `first` to `last`. False if they do not fit."""
        if first < 0 or last - first > BLOCK * (BLOCKS - 1):
            return False
        for b in range(first // BLOCK, last // BLOCK + 1):
            place = b % BLOCKS
            if self._held[place] != b:
                rows = slice(place * BLOCK, (place + 1) * BLOCK)
                self._pos[rows], self._vel[rows] = self._compute(np.arange(b * BLOCK, (b + 1) * BLOCK, dtype=float))
                self._held[place] = b
        return True

    def _compute(self, t: NDArray[np.float64], idx: ArrayLike | None = None) -> tuple[Vectors, Vectors]:
        """The same as `state`, from the orbits."""
        i = np.arange(len(self)) if idx is None else np.atleast_1d(np.asarray(idx, int))
        t = t[..., None]
        pos = np.zeros(np.broadcast_shapes(t.shape, i.shape) + (2,))
        vel = np.zeros_like(pos)
        while True:
            active = np.flatnonzero(i >= 0)
            active = active[self.parent[i[active]] >= 0]
            if active.size == 0:
                return pos, vel
            k = i[active]
            p, v = relative_state(
                self._a[k], self._e[k], self._omega[k], self._m0[k], self.mean_motion[k], t
            )
            pos[..., active, :] += p
            vel[..., active, :] += v
            i = np.where(i >= 0, self.parent[i], -1)

    def facing(self, t: ArrayLike, i: ArrayLike) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        """Angle and rate at which the frames of bodies `i` are turned at times `t`: towards the
        star for an asteroid, always 0 for the others."""
        i = np.asarray(i, int)
        return self._facing(*self._one_or_many(t, i), i)

    def attached(
        self, offset: Vectors, t: ArrayLike, i: ArrayLike, motion: Vectors | None = None
    ) -> tuple[Vectors, Vectors]:
        """Absolute position and velocity of points at `offset` in the frames of bodies `i`,
        where they move by `motion`: one body at many times, or many bodies at one time."""
        i = np.asarray(i, int)
        c, vc = self._one_or_many(t, i)
        angle, rate = self._facing(c, vc, i)
        out = rotate(offset, angle)
        v = vc + rate[..., None] * np.stack([-out[..., 1], out[..., 0]], axis=-1)
        return c + out, v if motion is None else v + rotate(motion, angle)

    def _one_or_many(self, t: ArrayLike, i: NDArray[np.int64]) -> tuple[Vectors, Vectors]:
        """As `state`, without the axis of the bodies when `i` is a single one."""
        p, v = self.state(t, i)
        return (p[..., 0, :], v[..., 0, :]) if i.ndim == 0 else (p, v)

    def _facing(self, p: Vectors, v: Vectors, i: NDArray[np.int64]) -> tuple[Vectors, Vectors]:
        turning = self._turning[i]  # the star is at the origin
        r2 = np.where(turning, np.einsum("...c,...c->...", p, p), 1.0)
        rate = (p[..., 0] * v[..., 1] - p[..., 1] * v[..., 0]) / r2
        return np.where(turning, np.arctan2(-p[..., 1], -p[..., 0]), 0.0), np.where(turning, rate, 0.0)

    def _attractor_positions(self, t: float) -> Vectors:
        """Positions of the bodies with mass: the same moment is asked for many times in a tick."""
        if t not in self._recent:
            if len(self._recent) >= 8:
                self._recent.pop(next(iter(self._recent)))
            self._recent[t] = self.state(t, self.attractors)[0]
        return self._recent[t]

    def gravity(self, p: Vectors, t: float) -> Vectors:
        """Acceleration at points p (m, 2): sum over all bodies with mass."""
        centres = self._attractor_positions(t)
        d = centres[None, :, :] - p[:, None, :]
        r2 = np.einsum("mkc,mkc->mk", d, d)
        return np.einsum("mk,mkc->mc", self.mu[self.attractors] / (r2 * np.sqrt(r2)), d)

    def dynamical_time(self, p: Vectors, t: float) -> NDArray[np.float64]:
        """Shortest characteristic time among the attractors: how finely to integrate."""
        centres = self._attractor_positions(t)
        r = np.linalg.norm(centres[None, :, :] - p[:, None, :], axis=-1)
        r = np.maximum(r, self.radius[self.attractors])
        return np.sqrt(r**3 / self.mu[self.attractors]).min(axis=1)

    def dominant(self, p: Vectors, t: float) -> NDArray[np.int64]:
        """Index of the body that dominates gravity at each point (sphere of influence)."""
        centres, _ = self.state(t, self._by_dominance)
        r = np.linalg.norm(centres[None, :, :] - p[:, None, :], axis=-1)
        inside = r <= self.influence_radius[self._by_dominance]
        return self._by_dominance[inside.argmax(axis=1)]

    def circular_velocity(self, p: Vectors, t: float) -> Vectors:
        """Velocity of the counter-clockwise circular orbit around the dominant body."""
        dom = self.dominant(p, t)
        c, vc = self.state(t)
        d = p - c[dom]
        r = np.linalg.norm(d, axis=1, keepdims=True)
        tangent = np.stack([-d[:, 1], d[:, 0]], axis=1) / r
        return vc[dom] + tangent * np.sqrt(self.mu[dom][:, None] / r)

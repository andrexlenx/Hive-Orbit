"""Velocity Verlet for ships, with substeps where gravity changes quickly."""

from __future__ import annotations

import numpy as np

from .bodies import BodySystem
from .orbits import Vectors

TIME_FRACTION = 0.05  # the step stays below this fraction of the dynamical time
MAX_LEVEL = 6  # at most 2**6 = 64 substeps per tick


def substep_levels(system: BodySystem, p: Vectors, t: float, dt: float) -> np.ndarray:
    """Exponent k for each ship: it will take 2**k substeps."""
    ratio = dt / (TIME_FRACTION * system.dynamical_time(p, t))
    return np.clip(np.ceil(np.log2(np.maximum(ratio, 1.0))), 0, MAX_LEVEL).astype(int)


def advance(
    system: BodySystem, p: Vectors, v: Vectors, thrust: Vectors, t: float, dt: float = 1.0
) -> tuple[Vectors, Vectors]:
    """Take ships from t to t + dt. `thrust` is an acceleration, constant over the tick."""
    p, v = p.copy(), v.copy()
    levels = substep_levels(system, p, t, dt)
    for k in np.unique(levels):
        s = np.flatnonzero(levels == k)
        n = 1 << int(k)
        h = dt / n
        ps, vs, ts = p[s], v[s], thrust[s]
        acc = system.gravity(ps, t) + ts
        for j in range(1, n + 1):
            vs = vs + 0.5 * h * acc
            ps = ps + h * vs
            acc = system.gravity(ps, t + j * h) + ts
            vs = vs + 0.5 * h * acc
        p[s], v[s] = ps, vs
    return p, v

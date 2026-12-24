"""Closed-form Keplerian orbits, vectorised.

An orbit is described relative to its parent body by:
  a      semi-major axis
  e      eccentricity (0 = circular)
  omega  angle of the periapsis
  m0     mean anomaly at tick 0
  n      signed mean motion: positive counter-clockwise, negative clockwise
"""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike, NDArray

Vectors = NDArray[np.float64]

_TOLERANCE = 1e-13
_MAX_ITERATIONS = 30


def mean_motion(mu: ArrayLike, a: ArrayLike) -> NDArray[np.float64]:
    """Kepler's third law: radians per tick."""
    return np.sqrt(np.asarray(mu, float) / np.asarray(a, float) ** 3)


def eccentric_anomaly(m: ArrayLike, e: ArrayLike) -> NDArray[np.float64]:
    """Solve E - e sin E = M with Newton's method."""
    m, e = np.broadcast_arrays(np.asarray(m, float), np.asarray(e, float))
    m = np.remainder(m + np.pi, 2 * np.pi) - np.pi
    ecc = m + e * np.sin(m)
    for _ in range(_MAX_ITERATIONS):
        step = (ecc - e * np.sin(ecc) - m) / (1 - e * np.cos(ecc))
        ecc = ecc - step
        if np.all(np.abs(step) < _TOLERANCE):
            break
    return ecc


def relative_state(
    a: ArrayLike, e: ArrayLike, omega: ArrayLike, m0: ArrayLike, n: ArrayLike, t: ArrayLike
) -> tuple[Vectors, Vectors]:
    """Position and velocity relative to the parent. The last axis is (x, y)."""
    a, e, omega, m0, n = (np.asarray(x, float) for x in (a, e, omega, m0, n))
    direction = np.where(n < 0, -1.0, 1.0)
    n_abs = np.abs(n)
    ecc = eccentric_anomaly(m0 + n_abs * np.asarray(t, float), e)
    c, s = np.cos(ecc), np.sin(ecc)
    b = a * np.sqrt(1 - e**2)
    rate = n_abs / (1 - e * c)  # dE/dt

    x, y = a * (c - e), direction * b * s
    vx, vy = -a * s * rate, direction * b * c * rate

    co, so = np.cos(omega), np.sin(omega)
    pos = np.stack(np.broadcast_arrays(co * x - so * y, so * x + co * y), axis=-1)
    vel = np.stack(np.broadcast_arrays(co * vx - so * vy, so * vx + co * vy), axis=-1)
    return pos, vel

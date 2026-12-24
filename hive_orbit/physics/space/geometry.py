"""Small pieces of plane geometry shared by the rest of the engine."""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike, NDArray

from .orbits import Vectors


def polar(r: float, angle: float) -> Vectors:
    return r * np.array([np.cos(angle), np.sin(angle)])


def turn_between(a: float, b: float) -> float:
    """Signed angle from direction a to direction b, in (-pi, pi]."""
    return float(np.arctan2(np.sin(b - a), np.cos(b - a)))


def rotate(v: Vectors, angle: ArrayLike) -> Vectors:
    """Turn vectors counter-clockwise, all by the same angle or each by its own."""
    co, si = np.cos(angle), np.sin(angle)
    return np.stack([co * v[..., 0] - si * v[..., 1], si * v[..., 0] + co * v[..., 1]], axis=-1)


def apart(place: Vectors, others: Vectors) -> float:
    """Room between a place around a body and the nearest of the others, wherever each is along
    its own radius: a ship above another one would block its way."""
    if len(others) == 0:
        return float("inf")
    r, ro = np.linalg.norm(place), np.linalg.norm(others, axis=1)
    inner = np.minimum(r, ro)[:, None]
    return float(np.linalg.norm(inner * (place / r - others / ro[:, None]), axis=1).min())


def nearest(place: Vectors, others: Vectors) -> float:
    """Distance between a place and the nearest of the others."""
    return float(np.linalg.norm(others - place, axis=1).min()) if len(others) else float("inf")


def closest(d: Vectors) -> tuple[NDArray[np.float64], NDArray[np.int64], NDArray[np.float64]]:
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

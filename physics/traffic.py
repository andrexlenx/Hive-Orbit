"""Ships that keep clear of each other, and what happens when they do not.

Each ship looks LOOKAHEAD ticks ahead. When it would pass too close to another one, it
pushes sideways, a little at a time. Avoiding costs energy and time: this is how agents
influence each other without talking.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .orbits import Vectors

LOOKAHEAD = 40
STEP = 4
MARGIN = 0.7  # free space wanted between two hulls
SAMPLES = np.arange(0, LOOKAHEAD + 1, STEP)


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


def _pairs(
    centre: Vectors, reach: NDArray[np.float64], active: NDArray[np.bool_]
) -> tuple[NDArray[np.int64], NDArray[np.int64]]:
    """Pairs i < j of discs that touch, when at least one of the two is active."""
    a = np.flatnonzero(active)
    d = centre[a, None] - centre[None]
    k, j = np.nonzero(np.einsum("ijc,ijc->ij", d, d) < (reach[a, None] + reach[None]) ** 2)
    i = a[k]
    once = (i < j) | ((i > j) & ~active[j])  # two active discs find each other twice
    i, j = np.minimum(i, j)[once], np.maximum(i, j)[once]
    order = np.lexsort((j, i))
    return i[order], j[order]


def avoidance(
    future: Vectors, yields: NDArray[np.bool_], radius: NDArray[np.float64], partner: NDArray[np.int64]
) -> Vectors:
    """Acceleration that each ship adds to pass clear of the others.

    `future` holds the expected positions at SAMPLES ticks from now (samples, ships, 2).
    Only ships with `yields` react. A ship ignores its `partner`, the one it goes to meet.
    """
    push = np.zeros(future.shape[1:])
    middle = future[len(SAMPLES) // 2]
    reach = np.linalg.norm(future - middle, axis=-1).max(axis=0) + radius + MARGIN / 2
    i, j = _pairs(middle, reach, yields)
    keep = (partner[i] != j) & (partner[j] != i)
    i, j = i[keep], j[keep]
    if i.size == 0:
        return push
    d = future[:, i] - future[:, j]
    r, k, u = closest(d)
    missing = radius[i] + radius[j] + MARGIN - r
    hit = missing > 0
    i, j, k, u, r, missing = i[hit], j[hit], k[hit], u[hit], r[hit], missing[hit]
    d = d[:, hit]
    pair = np.arange(len(i))
    motion = d[k + 1, pair] - d[k, pair]
    away = d[k, pair] + u[:, None] * motion
    head_on = r < 0.05  # no side is better: both turn to their own left
    left = np.stack([-motion[:, 1], motion[:, 0]], axis=1) + 1e-9
    away = np.where(head_on[:, None], left, away)
    away /= np.linalg.norm(away, axis=1, keepdims=True)
    time = np.maximum((k + u) * STEP, 6.0)
    strength = (2 * missing / time**2)[:, None] * away
    both = yields[i] & yields[j]
    np.add.at(push, i, strength * np.where(yields[i], np.where(both, 0.5, 1.0), 0.0)[:, None])
    np.add.at(push, j, -strength * np.where(yields[j], np.where(both, 0.5, 1.0), 0.0)[:, None])
    return push


@dataclass(frozen=True)
class Contact:
    a: int
    b: int
    speed: float  # at which the two hulls met


def separate(
    before: Vectors, pos: Vectors, vel: Vectors, mass: NDArray[np.float64],
    radius: NDArray[np.float64], movable: NDArray[np.bool_], partner: NDArray[np.int64],
) -> list[Contact]:
    """Hulls never overlap: correct `pos` and `vel` in place after one tick of motion.

    The whole stretch travelled in the tick is checked, so fast ships do not pass through
    each other. Contacts absorb the energy of the impact.
    """
    step = pos - before
    i, j = _pairs((before + pos) / 2, np.linalg.norm(step, axis=1) / 2 + radius, movable)
    keep = (partner[i] != j) & (partner[j] != i)
    contacts = []
    for a, b in zip(i[keep].tolist(), j[keep].tolist(), strict=True):
        d, w, size = before[a] - before[b], step[a] - step[b], radius[a] + radius[b]
        # first moment, as a fraction of the tick, at which the distance equals `size`
        A, B, C = w @ w, d @ w, d @ d - size**2
        if C <= 0:
            f = 0.0
        else:
            root = B * B - A * C
            if B >= 0 or root < 0 or (f := (-B - np.sqrt(root)) / A) > 1:
                continue
        q = d + f * w
        distance = np.linalg.norm(q)
        n = q / distance if distance > 1e-9 else np.array([1.0, 0.0])
        # the lighter one moves more; what cannot move counts as infinitely heavy
        ia, ib = movable[a] / mass[a], movable[b] / mass[b]
        share_a, share_b = ia / (ia + ib), ib / (ia + ib)
        speed = -float((vel[a] - vel[b]) @ n)
        if speed > 0:
            vel[a] += share_a * speed * n
            vel[b] -= share_b * speed * n
            pos[a] += share_a * (1 - f) * speed * n
            pos[b] -= share_b * (1 - f) * speed * n
        overlap = size - float(np.linalg.norm(pos[a] - pos[b]))
        if overlap > 0:
            m = pos[a] - pos[b]
            m = m / np.linalg.norm(m) if np.linalg.norm(m) > 1e-9 else n
            pos[a] += share_a * overlap * m
            pos[b] -= share_b * overlap * m
        contacts.append(Contact(a, b, max(speed, 0.0)))
    return contacts

"""The numeric loops where most of the time goes, compiled by Numba.

Everything here is plain arithmetic on arrays: what the numbers mean is explained in
`guidance.py` and `traffic.py`, which call it. The first run compiles, which takes a few
seconds; the result is kept in `__pycache__`.

A path is a cubic plus some bumps. `cubic` holds its four coefficients (4, 2), constant term
first; `at` and `push` hold the time and the displacement of each bump.
"""

from __future__ import annotations

import numpy as np
from numba import njit

POSITION, VELOCITY, ACCELERATION = 0, 1, 2


@njit(cache=True)
def evaluate(cubic, duration, at, push, t, order):
    """Position, velocity or acceleration along a path at times `t`."""
    out = np.empty((len(t), 2))
    for i in range(len(t)):
        s = t[i]
        for c in range(2):
            if order == POSITION:
                out[i, c] = cubic[0, c] + s * (cubic[1, c] + s * (cubic[2, c] + s * cubic[3, c]))
            elif order == VELOCITY:
                out[i, c] = cubic[1, c] + s * (2 * cubic[2, c] + s * 3 * cubic[3, c])
            else:
                out[i, c] = 2 * cubic[2, c] + s * 6 * cubic[3, c]
        for k in range(len(at)):
            # deflection of a beam clamped at both ends and loaded at one point
            left = s <= at[k]
            a, b = (at[k], duration - at[k]) if left else (duration - at[k], at[k])
            u = s if left else duration - s
            if order == POSITION:
                w = u**2 * (3 * a * duration - u * (3 * a + b)) / (2 * a**3 * b)
            elif order == VELOCITY:
                w = (1 if left else -1) * 3 * u * (2 * a * duration - u * (3 * a + b)) / (2 * a**3 * b)
            else:
                w = 3 * (a * duration - u * (3 * a + b)) / (a**3 * b)
            out[i, 0] += w * push[k, 0]
            out[i, 1] += w * push[k, 1]
    return out


@njit(cache=True)
def _segment(ax, ay, bx, by):
    """Closest point to the origin of the segment from a to b: squared distance, fraction. It takes
    numbers because passing arrays between compiled functions is slow in the inner loops."""
    wx, wy = bx - ax, by - ay
    u = -(ax * wx + ay * wy) / max(wx * wx + wy * wy, 1e-30)
    u = min(max(u, 0.0), 1.0)
    qx, qy = ax + u * wx, ay + u * wy
    return qx * qx + qy * qy, u


@njit(cache=True)
def _obstacle(x, times, first, centres, needed, coarse, bend):
    """The body that the path enters most deeply, -1 if there is none, with the time, the
    relative position and the relative motion."""
    last = len(times) - 1
    body, segment, fraction, deepest = -1, 0, 0.0, 0.0
    for b in range(centres.shape[1]):
        if needed[b] <= 0:
            continue  # nothing is there
        # a rough pass on few samples leaves out the bodies that are surely far
        near, far = False, (needed[b] + bend) ** 2
        ax, ay = x[0, 0] - first[b, 0], x[0, 1] - first[b, 1]
        for i in range(coarse, last + coarse, coarse):
            j = min(i, last)
            bx, by = x[j, 0] - centres[j, b, 0], x[j, 1] - centres[j, b, 1]
            if _segment(ax, ay, bx, by)[0] < far:
                near = True
                break
            ax, ay = bx, by
        if not near:
            continue
        nearest, at, along = np.inf, 0, 0.0
        ax, ay = x[0, 0] - first[b, 0], x[0, 1] - first[b, 1]
        for i in range(last):
            bx, by = x[i + 1, 0] - centres[i + 1, b, 0], x[i + 1, 1] - centres[i + 1, b, 1]
            r2, u = _segment(ax, ay, bx, by)
            if r2 < nearest:
                nearest, at, along = r2, i, u
            ax, ay = bx, by
        depth = (needed[b] - np.sqrt(nearest)) / needed[b]
        if depth > deepest:
            body, segment, fraction, deepest = b, at, along, depth
    if body < 0:
        return -1, 0.0, np.zeros(2), np.zeros(2)
    d = x[segment] - (centres[segment, body] if segment > 0 else first[body])
    motion = x[segment + 1] - centres[segment + 1, body] - d
    time = times[segment] + fraction * (times[segment + 1] - times[segment])
    return body, time, d + fraction * motion, motion


@njit(cache=True)
def _sideways(d, motion, needed, way):
    """How far to move the path to pass clear of an obstacle. way = 1 is the nearest side."""
    size = max(np.sqrt(motion[0] ** 2 + motion[1] ** 2), 1e-12)
    normal = np.array([-motion[1] / size, motion[0] / size])
    if d[0] * normal[0] + d[1] * normal[1] < 0:
        normal = -normal
    return way * normal * 1.05 * needed - d


@njit(cache=True)
def _delta_v(x, acc, times, first, centres, attractors, mu, max_thrust, boundary):
    """Delta-v spent by the engines up to each time. Empty if they are too weak or the path
    leaves the world."""
    spent = np.zeros(len(times))
    before = 0.0
    for i in range(len(times)):
        if x[i, 0] ** 2 + x[i, 1] ** 2 >= boundary**2:
            return spent[:0]
        ax, ay = acc[i, 0], acc[i, 1]
        for k in range(len(attractors)):
            b = attractors[k]
            dx = (centres[i, b, 0] if i > 0 else first[b, 0]) - x[i, 0]
            dy = (centres[i, b, 1] if i > 0 else first[b, 1]) - x[i, 1]
            r2 = dx * dx + dy * dy
            pull = mu[k] / (r2 * np.sqrt(r2))
            ax -= pull * dx
            ay -= pull * dy
        thrust = np.sqrt(ax * ax + ay * ay)
        if thrust > max_thrust:
            return spent[:0]
        if i > 0:
            spent[i] = spent[i - 1] + (thrust + before) / 2 * (times[i] - times[i - 1])
        before = thrust
    return spent


@njit(cache=True)
def route(
    cubic, duration, times, first, centres, needed, limit, max_thrust, boundary, attractors, mu, max_bumps, coarse, bend
):
    """Bend a cubic around the bodies in the way, on both sides of the first one, and keep the
    cheaper path. Returns its bumps and the delta-v spent over time, which is empty if there is
    no way. `first` replaces the first sample of `centres`."""
    at, push = np.zeros(max_bumps), np.zeros((max_bumps, 2))
    best_at, best_push, best_spent = at[:0].copy(), push[:0].copy(), np.zeros(0)
    x = evaluate(cubic, duration, at[:0], push[:0], times, POSITION)
    nearest = _obstacle(x, times, first, centres, needed, coarse, bend)
    for way in (1, -1):
        obstacle, bumps = nearest, 0
        while True:
            if obstacle[0] >= 0:
                if bumps == max_bumps:
                    break
                body, time, d, motion = obstacle
                # not too close to the ends, where even a small bump would need a huge thrust
                at[bumps] = min(max(time, 0.05 * duration), 0.95 * duration)
                push[bumps] = _sideways(d, motion, needed[body], way if bumps == 0 else 1)
                bumps += 1
            acc = evaluate(cubic, duration, at[:bumps], push[:bumps], times, ACCELERATION)
            if (acc[:, 0] ** 2 + acc[:, 1] ** 2).max() > limit**2:
                break
            if bumps > 0:
                x = evaluate(cubic, duration, at[:bumps], push[:bumps], times, POSITION)
                obstacle = _obstacle(x, times, first, centres, needed, coarse, bend)
            if obstacle[0] < 0:
                spent = _delta_v(x, acc, times, first, centres, attractors, mu, max_thrust, boundary)
                if len(spent) and (len(best_spent) == 0 or spent[-1] < best_spent[-1]):
                    best_at, best_push, best_spent = at[:bumps].copy(), push[:bumps].copy(), spent
                break
        if nearest[0] < 0:
            break  # nothing in the way: there are no sides to choose
    return best_at, best_push, best_spent


@njit(cache=True)
def reachable(p, v, times, centre, speed, distance, limit):
    """Which arrivals an unobstructed trip can meet without exceeding `limit`, and the side of
    the target that faces the ship at each one. `times` are measured from the departure."""
    ok, side = np.empty(len(times), np.bool_), np.empty((len(times), 2))
    for i in range(len(times)):
        t = times[i]
        dx, dy = p[0] - centre[i, 0], p[1] - centre[i, 1]
        size = max(np.sqrt(dx * dx + dy * dy), 1e-12)
        side[i, 0], side[i, 1] = dx / size, dy / size
        start, end = 0.0, 0.0  # squared acceleration at the two ends, where it is highest
        for c in range(2):
            zem = centre[i, c] + side[i, c] * distance - p[c] - v[c] * t
            zev = speed[i, c] - v[c]
            start += (6 * zem / t**2 - 2 * zev / t) ** 2
            end += (-6 * zem / t**2 + 4 * zev / t) ** 2
        ok[i] = max(start, end) <= limit**2
    return ok, side


@njit(cache=True)
def clear(x, centres, needed, but):
    """Whether a polyline keeps the distance `needed` from every body except `but`."""
    for b in range(centres.shape[1]):
        if b == but:
            continue
        ax, ay = x[0, 0] - centres[0, b, 0], x[0, 1] - centres[0, b, 1]
        for i in range(1, len(x)):
            bx, by = x[i, 0] - centres[i, b, 0], x[i, 1] - centres[i, b, 1]
            if _segment(ax, ay, bx, by)[0] < needed[b] ** 2:
                return False
            ax, ay = bx, by
    return True


@njit(cache=True)
def touching(centre, reach, active):
    """Pairs i < j of discs that touch, when at least one of the two is active."""
    first, second = [], []
    for i in range(len(centre)):
        for j in range(i + 1, len(centre)):
            if active[i] or active[j]:
                dx, dy, r = centre[i, 0] - centre[j, 0], centre[i, 1] - centre[j, 1], reach[i] + reach[j]
                if dx * dx + dy * dy < r * r:
                    first.append(i)
                    second.append(j)
    return np.array(first, dtype=np.int64), np.array(second, dtype=np.int64)

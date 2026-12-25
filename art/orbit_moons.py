"""Orbit style: what the four large moons of Jupiter share. Craters, their rays, long lines on the sphere.

Longitudes are positive to the east, from the side that faces Jupiter: 70 is 290 W on the usual maps."""
import numpy as np


def gradient(id_, *colors):
    """A fill lit from the upper left."""
    stops = "".join(f'<stop offset="{k / (len(colors) - 1):g}" stop-color="{c}"/>' for k, c in enumerate(colors))
    return f'<linearGradient id="{id_}" x1="0.15" y1="0.1" x2="0.85" y2="0.9">{stops}</linearGradient>'


def rim_gradient(dark):
    return ('<linearGradient id="craterRim" x1="0.15" y1="0.1" x2="0.85" y2="0.9">'
            '<stop offset="0" stop-color="#ffffff" stop-opacity="0.28"/><stop offset="0.5" stop-color="#ffffff" stop-opacity="0.05"/>'
            f'<stop offset="1" stop-color="{dark}" stop-opacity="0.28"/></linearGradient>')


def crater(b, la, lo, r, fill="craterFloor", edge="#ffffff"):
    """A rim and a floor, or nothing if it is not all on the side that we see."""
    points = 18 if r < 1 else 32
    d = b.circle_d(la, lo, r, points, vmin=0.05)
    if d is None:
        return ""
    return (f'<path d="{b.circle_d(la, lo, r * 1.18, points, vmin=0)}" fill="url(#craterRim)"/>'
            f'<path d="{d}" fill="url(#{fill})" stroke="{edge}" stroke-opacity="0.35" stroke-width="0.8"/>')


def scatter(b, n, size, placed=(), gap=1.15, allowed=None):
    """Up to n places (latitude, longitude, radius) on the visible side, clear of each other and of those
    already `placed`. `size` gives a radius; `allowed`, a mask of the disk, says where they can be."""
    placed, out = list(placed), []
    for _ in range(60 * n):
        if len(out) == n:
            break
        la = np.degrees(np.arcsin(b.rng.uniform(-0.99, 0.99)))
        lo = np.degrees(b.g0) + b.rng.uniform(-88, 88)
        r = float(size())
        x, y, front = b.proj(la, lo)
        if front < 0.08 or (allowed is not None and not allowed[int(y - b.CY + b.R), int(x - b.CX + b.R)]):
            continue
        if any(np.hypot(la - a, ((lo - c + 180) % 360 - 180) * np.cos(np.radians(la))) < (r + q) * gap for a, c, q in placed):
            continue
        placed.append((la, lo, r))
        out.append((la, lo, r))
    return out


def ahead(la, lo, bearing, distance):
    """The points at some distances (degrees) along the great circle that leaves a place with a bearing."""
    a, g, z, d = (np.radians(v) for v in (la, lo, bearing, np.asarray(distance, float)))
    lat = np.arcsin(np.sin(a) * np.cos(d) + np.cos(a) * np.sin(d) * np.cos(z))
    lon = g + np.arctan2(np.sin(z) * np.sin(d) * np.cos(a), np.cos(d) - np.sin(a) * np.sin(lat))
    return np.degrees(lat), np.degrees(lon)


def rays(b, la, lo, n, start, length, width, opacity=(0.14, 0.32)):
    """What an impact threw out: streaks from `start` degrees to a random length."""
    out = []
    for k in range(n):
        bearing = 360 * (k + b.rng.uniform(-0.35, 0.35)) / n
        d = b.line_d(*ahead(la, lo, bearing, np.linspace(start, b.rng.uniform(*length), 14)))
        if d:
            out.append(f'<path d="{d}" stroke-width="{b.rng.uniform(*width):.1f}" opacity="{b.rng.uniform(*opacity):.2f}"/>')
    return "".join(out)


def distance(b, la, lo):
    """Degrees on the sphere from a place, for each pixel of the disk."""
    a, g = np.radians(la), np.radians(lo)
    lat, lon = np.radians(b.lat), np.radians(b.lon)
    return np.degrees(np.arccos(np.clip(np.sin(a) * np.sin(lat) + np.cos(a) * np.cos(lat) * np.cos(lon - g), -1, 1)))

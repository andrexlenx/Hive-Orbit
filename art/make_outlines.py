"""Measures the outline of the asteroids in their drawings, so that ships land where the rock is drawn.

Run it after `make_asteroid.py`. It writes hive_orbit/physics/space/outlines.json: for each spectral class, the distance of
the surface from the centre, as a share of the contact radius, at equal steps counter-clockwise from the
direction the light comes from. The engine turns that direction towards the star, and so does the map."""
import json
import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "hive_orbit" / "physics" / "space" / "outlines.json"
# file, and canvas units that match the contact radius: the same as in web/src/sprites.ts
DRAWINGS = {"C": ("AsteroidCarbon", 400), "S": ("AsteroidStony", 680), "M": ("AsteroidMetallic", 655)}
LIGHT = np.arctan2(200, -180)            # where the light comes from in the drawings, with y up
STEPS = 720


def outline(file, size):
    svg = (ROOT / "web" / "src" / "art" / f"{file}.svg").read_text(encoding="utf-8")
    cx, cy = map(float, re.search(r'data-part="asteroid" style="transform-origin:([\d.]+)px ([\d.]+)px"', svg).groups())
    path = re.search(r'<clipPath id="[^"]*-body"><path d="M([^"]+)Z"', svg)[1]
    p = np.array([[float(v) for v in point.split(",")] for point in path.split()]) - (cx, cy)
    p[:, 1] *= -1
    if (p[:, 0] * np.roll(p[:, 1], -1) - p[:, 1] * np.roll(p[:, 0], -1)).sum() < 0:
        p = p[::-1]                      # counter-clockwise
    out = []
    for a in LIGHT + np.arange(STEPS) * 2 * np.pi / STEPS:   # where a ray from the centre crosses the outline
        side = p @ (-np.sin(a), np.cos(a))
        k = np.flatnonzero((side <= 0) & (np.roll(side, -1) > 0))
        q, s = np.roll(p, -1, axis=0)[k], np.roll(side, -1)[k]
        u = (-side[k] / (s - side[k]))[:, None]
        crossing = (p[k] + u * (q - p[k])) @ (np.cos(a), np.sin(a))
        crossing = crossing[crossing > 0]
        assert len(crossing) == 1, f"{file}: the centre does not see all of the outline"
        out.append(round(float(crossing[0]) / size, 4))
    return out


if __name__ == "__main__":
    OUT.write_text(json.dumps({k: outline(*d) for k, d in DRAWINGS.items()}) + "\n", encoding="utf-8")
    print(OUT.name)

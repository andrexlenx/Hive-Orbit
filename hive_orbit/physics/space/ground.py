"""The surface of the asteroids, and the places where a ship can land on it.

The outlines are the ones of the drawings (`outlines.json`, written by art/make_outlines.py).
Everything is in the frame of the asteroid, see `BodySystem.facing`.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import ArrayLike, NDArray

from .bodies import BodySystem
from .orbits import Vectors

OUTLINES = {k: np.array(v) for k, v in json.loads(
    (Path(__file__).resolve().parent / "outlines.json").read_text(encoding="utf-8")).items()}
DIRECTIONS = 72  # tried around an asteroid when looking for places to land
FOOTPRINT = 0.3  # half of the ground that the legs and the drill of a miner need
ROUGHNESS = 0.06  # how much that ground may stray from a straight line
SLOPE = np.radians(40)  # steepest ground accepted, against the direction of the centre
HALF_WIDTH, LENGTH = 0.25, 1.0  # of a landed hull


@dataclass(frozen=True)
class Sites:
    """Where the centre of a landed ship can be, and where its nose points."""

    places: Vectors
    noses: NDArray[np.float64]


class Ground:
    def __init__(self, bodies: BodySystem) -> None:
        self.bodies = bodies
        self._sites: dict[tuple[int, float], Sites] = {}

    def turn(self, body: int) -> tuple[float, int]:
        """How an asteroid is turned with respect to its drawing, and 1 or -1 if it is mirrored:
        two of the same class do not look the same. The map needs it too."""
        seed = self.bodies.bodies[body].data.get("shape_seed", 0)
        return (seed % 101) / 100 - 0.5, 1 if seed % 2 else -1

    def height(self, body: int, angle: ArrayLike) -> NDArray[np.float64]:
        """Distance of the surface from the centre, in some directions."""
        outline = OUTLINES[self.bodies.bodies[body].data.get("spectral_class", "C")]
        tilt, mirror = self.turn(body)
        steps = mirror * (np.asarray(angle) + tilt) * len(outline) / (2 * np.pi)
        return self.bodies.radius[body] * np.interp(steps, np.arange(len(outline)), outline, period=len(outline))

    def sites(self, body: int, landing_height: float) -> Sites:
        """Places where the ground is flat enough, for a ship whose centre stays at
        `landing_height` above it. There are always some: at worst, the flattest."""
        key = body, landing_height
        if key not in self._sites:
            self._sites[key] = self._find_sites(body, landing_height)
        return self._sites[key]

    def _find_sites(self, body: int, landing_height: float) -> Sites:
        angle = 2 * np.pi * np.arange(DIRECTIONS) / DIRECTIONS
        around = np.linspace(-FOOTPRINT, FOOTPRINT, 9) / self.height(body, angle)[:, None]
        ground = self._surface(body, angle[:, None] + around)
        along = ground[:, -1] - ground[:, 0]
        along /= np.linalg.norm(along, axis=1, keepdims=True)
        up = np.stack([along[:, 1], -along[:, 0]], axis=1)
        middle = ground.mean(axis=1)
        roughness = np.abs(np.einsum("sgc,sc->sg", ground - middle[:, None], up)).max(axis=1)
        slope = np.arccos(np.clip(np.einsum("sc,sc->s", up, _unit(middle)), -1, 1))
        # no corner of the hull inside the rock
        rise, side = (x.ravel()[:, None] for x in np.meshgrid(
            landing_height / 2 + np.linspace(0, LENGTH, 6), [-HALF_WIDTH, HALF_WIDTH]))
        hull = middle[:, None] + rise * up[:, None] + side * along[:, None]
        inside = np.linalg.norm(hull, axis=-1) < self.height(body, np.arctan2(hull[..., 1], hull[..., 0]))
        fit = np.maximum(roughness / ROUGHNESS, slope / SLOPE) + 100 * inside.any(axis=1)
        good = fit <= max(1.0, np.sort(fit)[DIRECTIONS // 12])
        up = up[good]
        return Sites(middle[good] + landing_height * up, np.arctan2(-up[:, 1], -up[:, 0]))

    def _surface(self, body: int, angle: NDArray[np.float64]) -> Vectors:
        return self.height(body, angle)[..., None] * np.stack([np.cos(angle), np.sin(angle)], axis=-1)


def _unit(v: Vectors) -> Vectors:
    return v / np.linalg.norm(v, axis=-1, keepdims=True)

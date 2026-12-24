"""Stretches of a trip, the basic moves from rest to rest, and the trip they make up."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from hive_orbit.physics.space.orbits import Vectors


@dataclass(frozen=True)
class Leg:
    """A stretch of a trip, one row per tick, both ends included."""

    pos: Vectors
    vel: Vectors
    delta_v: NDArray[np.float64]  # spent since the start of the leg
    guided: bool = False  # on a reserved lane: the others give way
    assisted: bool = False  # somebody else supplies the energy

    @property
    def duration(self) -> int:
        return len(self.pos) - 1


def join(legs: list[Leg]) -> Leg:
    """Legs in a row: each one starts where the previous one ends."""
    spent = np.cumsum([0.0] + [leg.delta_v[-1] for leg in legs])
    return Leg(
        np.concatenate([legs[0].pos[:1]] + [leg.pos[1:] for leg in legs]),
        np.concatenate([legs[0].vel[:1]] + [leg.vel[1:] for leg in legs]),
        np.concatenate([[0.0]] + [leg.delta_v[1:] + s for leg, s in zip(legs, spent, strict=False)]),
        all(leg.guided for leg in legs), all(leg.assisted for leg in legs),
    )


@dataclass(frozen=True)
class Trip:
    """A plan. Row k of the tables is the state at tick start + k."""

    ship: int
    target: int  # body where the trip ends, -1 if it ends beside a derelict or in the Dyson ring
    start: int
    energy: float
    offset: NDArray[np.float64]  # of the final place, in the frame of the target
    pos: Vectors
    vel: Vectors
    energy_left: NDArray[np.float64]  # still to spend at each tick
    guided: NDArray[np.bool_]  # on a reserved lane: the others give way
    assisted: NDArray[np.bool_]  # it costs no energy
    partner: int = -1  # ship to stop beside
    slot: tuple[int, int] | None = None  # waiting slot held at the station
    terminal: int | None = None
    ring_slot: int = -1  # of the Dyson ring, where the trip ends
    nose: float | None = None  # where it points once landed, in the frame of the target

    @property
    def duration(self) -> int:
        return len(self.pos) - 1

    @property
    def arrival(self) -> int:
        return self.start + self.duration


def progress(effort: float, limit: float) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Smooth step s^3 (10 - 15 s + 6 s^2) from rest to rest, and its rate per tick."""
    duration = max(int(np.ceil(np.sqrt(effort / limit))), 2)
    s = np.arange(duration + 1) / duration
    return s**3 * (10 - 15 * s + 6 * s**2), 30 * s**2 * (1 - s) ** 2 / duration


def _leg(pos: Vectors, vel: Vectors, guided: bool, assisted: bool) -> Leg:
    steps = np.linalg.norm(np.diff(vel, axis=0), axis=1) * (not assisted)
    return Leg(pos, vel, np.append(0.0, np.cumsum(steps)), guided, assisted)


def line(a: Vectors, b: Vectors, limit: float, assisted: bool = True) -> Leg:
    """Straight move between two points at rest, with acceleration below `limit`. By default the
    station powers it, so a ship without energy never blocks a lane."""
    d = b - a
    s, rate = progress(5.774 * float(np.linalg.norm(d)), limit)
    return _leg(a + s[:, None] * d, rate[:, None] * d, True, assisted)


def arc(start: Vectors, angle: float, limit: float, guided: bool = True) -> Leg:
    """Turn around the origin by `angle`, from rest to rest."""
    r, th0 = float(np.linalg.norm(start)), np.arctan2(start[1], start[0])
    s, rate = progress(r * (5.774 * abs(angle) + (1.875 * angle) ** 2), limit)
    th = th0 + angle * s
    out = np.stack([np.cos(th), np.sin(th)], axis=1)
    return _leg(r * out, (r * angle * rate)[:, None] * np.stack([-out[:, 1], out[:, 0]], axis=1), guided, guided)

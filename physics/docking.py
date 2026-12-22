"""Where ships wait and dock around a station, and the guided moves between those places.

Everything is in the frame of the station, which does not rotate. Sizes come from the
Orbit MegaStation: two terminals, one up and one down, each fits a ship nose first.

      rings of 16 waiting slots, in columns that point at the station
      a free lane above and below, used only to leave
      an inner circle, used only to go from the first ring to a terminal
      a construction bay on the left, where new ships appear; its lane out runs
      between two columns

A ship waits in the innermost free slot of its column and moves inward as places
free up. No waiting ship ever stands in the way of another one.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .orbits import Vectors

TERMINALS = np.radians([90.0, -90.0])  # direction of each terminal from the centre
DOCKED_DISTANCE = 1.85  # centre of a docked ship: nose on the port, pods clear of the arms
BAY_DISTANCE, BAY_DIRECTION = 1.9, np.pi  # centre of the construction bay
GATE_DISTANCE = 5.3  # radius of the inner circle
RINGS = np.array([7.6, 10.2, 12.8])
_HALF = np.radians(np.linspace(-73, 73, 8))
COLUMNS = np.concatenate([_HALF, _HALF + np.pi])
ZONE_RADIUS = float(RINGS[-1]) + 0.65  # closed to ships that are only passing by
FREE = -1


@dataclass(frozen=True)
class Leg:
    """A stretch of a trip, one row per tick, both ends included."""

    pos: Vectors
    vel: Vectors
    delta_v: NDArray[np.float64]  # spent since the start of the leg
    guided: bool = False  # on a reserved lane: the others give way, the station supplies the energy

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
        all(leg.guided for leg in legs),
    )


def polar(r: float, angle: float) -> Vectors:
    return r * np.array([np.cos(angle), np.sin(angle)])


def progress(effort: float, limit: float) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Smooth step s^3 (10 - 15 s + 6 s^2) from rest to rest, and its rate per tick."""
    duration = max(int(np.ceil(np.sqrt(effort / limit))), 2)
    s = np.arange(duration + 1) / duration
    return s**3 * (10 - 15 * s + 6 * s**2), 30 * s**2 * (1 - s) ** 2 / duration


def _leg(pos: Vectors, vel: Vectors, guided: bool) -> Leg:
    # the station powers the moves on its lanes, so a ship without energy never blocks them
    steps = np.linalg.norm(np.diff(vel, axis=0), axis=1) * (not guided)
    return Leg(pos, vel, np.append(0.0, np.cumsum(steps)), guided)


def line(a: Vectors, b: Vectors, limit: float) -> Leg:
    """Straight move between two points at rest, with acceleration below `limit`."""
    d = b - a
    s, rate = progress(5.774 * float(np.linalg.norm(d)), limit)
    return _leg(a + s[:, None] * d, rate[:, None] * d, True)


def arc(start: Vectors, angle: float, limit: float, guided: bool = True) -> Leg:
    """Turn around the origin by `angle`, from rest to rest."""
    r, th0 = float(np.linalg.norm(start)), np.arctan2(start[1], start[0])
    s, rate = progress(r * (5.774 * abs(angle) + (1.875 * angle) ** 2), limit)
    th = th0 + angle * s
    out = np.stack([np.cos(th), np.sin(th)], axis=1)
    return _leg(r * out, (r * angle * rate)[:, None] * np.stack([-out[:, 1], out[:, 0]], axis=1), guided)


def turn_between(a: float, b: float) -> float:
    """Signed angle from direction a to direction b, in (-pi, pi]."""
    return float(np.arctan2(np.sin(b - a), np.cos(b - a)))


class Harbor:
    """Who holds each slot and each terminal of a station. A place is held from the moment
    a ship leaves for it."""

    def __init__(self) -> None:
        self.slots = np.full((len(COLUMNS), len(RINGS)), FREE)
        self.terminals = np.full(len(TERMINALS), FREE)
        self.bay = FREE
        self.inbound: dict[int, int] = {}  # arrival tick of the ships on their way to a slot

    def slot_of(self, ship: int) -> tuple[int, int] | None:
        found = np.argwhere(self.slots == ship)
        return (int(found[0][0]), int(found[0][1])) if len(found) else None

    def terminal_of(self, ship: int) -> int | None:
        found = np.flatnonzero(self.terminals == ship)
        return int(found[0]) if len(found) else None

    def release(self, ship: int) -> None:
        self.slots[self.slots == ship] = FREE
        self.terminals[self.terminals == ship] = FREE
        if self.bay == ship:
            self.bay = FREE
        self.inbound.pop(ship, None)

    def open_ring(self, column: int, arrival: int) -> int | None:
        """Innermost slot that a ship arriving then can reach from outside. None if there is none."""
        held = np.flatnonzero(self.slots[column] != FREE)
        # whoever goes further in must already have passed
        if any(self.inbound.get(int(s), -1) >= arrival - 1 for s in self.slots[column, held]):
            return None
        ring = 0 if held.size == 0 else int(held[-1]) + 1
        return ring if ring < len(RINGS) else None


def slot_position(column: int, ring: int) -> Vectors:
    return polar(RINGS[ring], COLUMNS[column])


def way_in(column: int, ring: int, outside: float, limit: float) -> Leg:
    return line(polar(outside, COLUMNS[column]), slot_position(column, ring), limit)


def way_out(place: Vectors, outside: float, limit: float) -> Leg:
    """From a terminal, the bay or a slot, straight away from the station."""
    return line(place, place * (outside / np.linalg.norm(place)), limit)


def way_to_terminal(column: int, terminal: int, limit: float) -> Leg:
    """From the first ring, along the inner circle, then nose first into the terminal."""
    start, gate = polar(GATE_DISTANCE, COLUMNS[column]), polar(GATE_DISTANCE, TERMINALS[terminal])
    return join([
        line(slot_position(column, 0), start, limit),
        arc(start, turn_between(COLUMNS[column], TERMINALS[terminal]), limit),
        line(gate, polar(DOCKED_DISTANCE, TERMINALS[terminal]), limit),
    ])

"""Where ships wait and dock around a station, and the guided moves between those places.

Everything is in the frame of the station, which does not rotate. Sizes come from the
drawings of the MegaStation, one for each level. A higher level has more terminals, half of them
up and half down, each fits a ship nose first, and more construction bays, on the left and then
on the right too, where new ships appear.

      rings of 16 waiting slots, in columns that point at the station
      four free lanes, up, down, left and right between the columns, used only to leave
      an inner circle, used to go from the first ring to a terminal, and from the places
      that are not in front of a free lane to the nearest one

A ship waits in the innermost free slot of its column and moves inward as places
free up. No waiting ship ever stands in the way of another one.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from hive_orbit.physics.flight.legs import Leg, arc, join, line
from hive_orbit.physics.space.geometry import polar, turn_between
from hive_orbit.physics.space.orbits import Vectors

GATE_DISTANCE = 5.3  # radius of the inner circle
RINGS = np.array([7.6, 10.2, 12.8])
_HALF = np.radians(np.linspace(-73, 73, 8))
COLUMNS = np.concatenate([_HALF, _HALF + np.pi])
ZONE_RADIUS = float(RINGS[-1]) + 0.65  # closed to ships that are only passing by
FREE = -1

UP, DOWN, RIGHT, LEFT = np.pi / 2, -np.pi / 2, 0.0, np.pi  # of the free lanes
DOCKED_DISTANCE = 1.85  # centre of a docked ship: nose on the port, pods clear of the arms
DRAWING_SCALE = 380.0  # units of the drawings in one of the engine
_NOSE = DOCKED_DISTANCE - 330 / DRAWING_SCALE  # from the row of a terminal in the drawings to the ship


@dataclass(frozen=True)
class Place:
    """A terminal or a construction bay: where the ship is, the direction from the centre in which
    its way meets the inner circle, and the one of the free lane that it takes to leave."""

    at: Vectors
    gate: float
    lane: float


@dataclass(frozen=True)
class Level:
    terminals: tuple[Place, ...]
    bays: tuple[Place, ...]


def _terminals(*rows: tuple[float, float]) -> tuple[Place, ...]:
    """The upper ones, from x and height in the drawing, then the same below."""
    return tuple(_beside(x / DRAWING_SCALE, sign * (y / DRAWING_SCALE + _NOSE), UP if sign > 0 else DOWN)
                 for sign in (1, -1) for x, y in rows)


def _beside(x: float, y: float, lane: float) -> Place:
    """A place whose way to the inner circle is parallel to its lane."""
    if lane in (UP, DOWN):
        gate = np.arctan2(np.sign(y) * np.sqrt(GATE_DISTANCE**2 - x**2), x)
    else:
        gate = np.arctan2(y, np.sign(x) * np.sqrt(GATE_DISTANCE**2 - y**2))
    return Place(np.array([x, y]), float(gate), lane)


def _in_front(distance: float, lane: float) -> Place:
    return Place(polar(distance, lane), lane, lane)


_X, _Y = 1082 / DRAWING_SCALE, 265 / DRAWING_SCALE  # of the four bays of the last level
LEVELS = (
    Level((_in_front(DOCKED_DISTANCE, UP), _in_front(DOCKED_DISTANCE, DOWN)), (_in_front(1.9, LEFT),)),
    Level(_terminals((-400, 400), (400, 400)),
          (_in_front(1002 / DRAWING_SCALE, LEFT), _in_front(1002 / DRAWING_SCALE, RIGHT))),
    Level(_terminals((-720, 580), (0, 650), (720, 580)),
          (_beside(-_X, _Y, LEFT), _beside(-_X, -_Y, LEFT), _beside(_X, _Y, RIGHT), _beside(_X, -_Y, RIGHT))),
)


class Harbor:
    """Who holds each slot and each terminal of a station. A place is held from the moment
    a ship leaves for it."""

    def __init__(self, level: int = 1) -> None:
        self.slots = np.full((len(COLUMNS), len(RINGS)), FREE)
        self.inbound: dict[int, int] = {}  # arrival tick of the ships on their way to a slot
        self.reshape(level)

    def reshape(self, level: int) -> None:
        """Only when it is `quiet`. The waiting slots stay as they are."""
        self.level, self.places = level, LEVELS[level - 1]
        self.terminals = np.full(len(self.places.terminals), FREE)
        self.bays = np.full(len(self.places.bays), FREE)

    @property
    def quiet(self) -> bool:
        """Whether nobody is at a terminal or in a bay, or on its way to one."""
        return bool((self.terminals == FREE).all() and (self.bays == FREE).all())

    def slot_of(self, ship: int) -> tuple[int, int] | None:
        found = np.argwhere(self.slots == ship)
        return (int(found[0][0]), int(found[0][1])) if len(found) else None

    def terminal_of(self, ship: int) -> int | None:
        found = np.flatnonzero(self.terminals == ship)
        return int(found[0]) if len(found) else None

    def place_of(self, ship: int) -> Place | None:
        """The terminal or the bay of a ship. None if it is in a slot."""
        for held, places in ((self.terminals, self.places.terminals), (self.bays, self.places.bays)):
            found = np.flatnonzero(held == ship)
            if len(found):
                return places[found[0]]
        return None

    def release(self, ship: int) -> None:
        self.slots[self.slots == ship] = FREE
        self.terminals[self.terminals == ship] = FREE
        self.bays[self.bays == ship] = FREE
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


def way_out(start: Vectors, place: Place | None, outside: float, limit: float) -> Leg:
    """Straight away from the station, for a ship in a slot or in front of a free lane. From the other places
    the ship first reaches the lane along the inner circle."""
    if place is None or place.gate == place.lane:
        return line(start, start * (outside / np.linalg.norm(start)), limit)
    gate = polar(GATE_DISTANCE, place.gate)
    return join([
        line(start, gate, limit),
        arc(gate, turn_between(place.gate, place.lane), limit),
        line(polar(GATE_DISTANCE, place.lane), polar(outside, place.lane), limit),
    ])


def way_to_terminal(column: int, terminal: Place, limit: float) -> Leg:
    """From the first ring, along the inner circle, then nose first into the terminal."""
    start, gate = polar(GATE_DISTANCE, COLUMNS[column]), polar(GATE_DISTANCE, terminal.gate)
    return join([
        line(slot_position(column, 0), start, limit),
        arc(start, turn_between(COLUMNS[column], terminal.gate), limit),
        line(gate, terminal.at, limit),
    ])

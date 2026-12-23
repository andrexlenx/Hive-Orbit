"""What is measured from the outside: no agent knows any of it."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import numpy as np
from mesa.datacollection import DataCollector

from physics.ships import ShipStatus

from .environment import Warehouse
from .ship import State

if TYPE_CHECKING:
    from .model import HiveOrbit


def _in_state(*states: State):
    return lambda m: sum(a.state in states for a in m.ships.values())


def _hull(kind: str):
    return lambda m: sum(a.hull == kind for a in m.ships.values())


def _calls(what: str):
    return lambda m: m.calls[what]


def _status(status: ShipStatus):
    return lambda m: int(np.count_nonzero(m.engine.ships.status == status))


def _stored(what: Callable[[Warehouse], float]):
    """The total of all the stations."""
    return lambda m: sum(what(w) for w in m.environment.warehouses.values())


REPORTERS = {
    "tick": lambda m: m.engine.tick,
    "harvested": lambda m: m.engine.harvested,
    "power": lambda m: m.engine.power(),
    "collectors": _status(ShipStatus.INSTALLED),
    "delivered": _stored(lambda w: float(w.delivered.sum())),
    "metal": _stored(lambda w: float(w.stock[0])),
    "silicate": _stored(lambda w: float(w.stock[1])),
    "energy": _stored(lambda w: w.energy),
    "recharged": _stored(lambda w: w.recharged),
    "miners": _hull("miner"),
    "haulers": _hull("hauler"),
    "exploring": _in_state(State.EXPLORING),
    "digging": _in_state(State.DIGGING),
    "full": _in_state(State.FULL),
    "queueing": _in_state(State.QUEUEING, State.ASSIGNED),
    "stranded": _in_state(State.STRANDED),
    "lost": _status(ShipStatus.LOST),
    "calls": _calls("transport made"),
    "served": _calls("transport served"),
    "unheard": _calls("transport unheard"),
    "unanswered": _calls("transport unanswered"),
    "lapsed": _calls("transport lapsed"),
    "rescued": _calls("rescue served"),
    "arcs": _calls("arc agreed"),
    "arcs_refused": _calls("arc refused"),
    "messages": lambda m: m.network.sent.total(),
}


def collector_of_metrics() -> DataCollector:
    return DataCollector(model_reporters=REPORTERS)

"""What is measured from the outside: no agent knows any of it."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
from mesa.datacollection import DataCollector

from physics.ships import ShipStatus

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


REPORTERS = {
    "tick": lambda m: m.engine.tick,
    "harvested": lambda m: m.engine.harvested,
    "power": lambda m: m.engine.power(),
    "collectors": _status(ShipStatus.INSTALLED),
    "delivered": lambda m: float(m.environment.delivered.sum()),
    "metal": lambda m: float(m.environment.stock[0]),
    "silicate": lambda m: float(m.environment.stock[1]),
    "energy": lambda m: m.environment.energy,
    "recharged": lambda m: m.environment.recharged,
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
    "messages": lambda m: m.network.sent.total(),
}


def collector_of_metrics() -> DataCollector:
    return DataCollector(model_reporters=REPORTERS)

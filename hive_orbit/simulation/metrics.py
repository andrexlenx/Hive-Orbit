"""What is measured from the outside: no agent knows any of it."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import numpy as np
from mesa.datacollection import DataCollector

from hive_orbit.agents.ships.ship import State
from hive_orbit.physics.ships import ShipStatus

from .environment import Warehouse

if TYPE_CHECKING:
    from hive_orbit.agents.stations.station import Station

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
    "delivered_metal": _stored(lambda w: float(w.delivered[0])),
    "delivered_silicate": _stored(lambda w: float(w.delivered[1])),
    "mined_metal": lambda m: float(m.environment.mined[0]),
    "mined_silicate": lambda m: float(m.environment.mined[1]),
    "metal": _stored(lambda w: float(w.stock[0])),
    "silicate": _stored(lambda w: float(w.stock[1])),
    "energy": _stored(lambda w: w.energy),
    "recharged": _stored(lambda w: w.recharged),
    "stations": lambda m: len(m.stations),
    "upgrades": lambda m: sum(s.upgrading.level - 1 for s in m.stations.values()),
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


# One row for each station, every time that the others are measured. `waited` adds up the length
# of the queue at every tick: the difference between two rows gives the mean in between.
STATION_COLUMNS = ("tick", "station", "level", "waited", "energy", "metal", "silicate", "miners", "haulers", "collectors")


def measure_station(s: Station) -> dict[str, float | str]:
    (metal, silicate), built = s.warehouse.stock.tolist(), s.production.built
    return {"tick": s.tick, "station": s.name, "level": s.upgrading.level, "waited": s.terminals.waited, "energy": s.warehouse.energy, "metal": metal,
            "silicate": silicate, "miners": built["miner"], "haulers": built["hauler"],
            "collectors": built["collector"]}


def collector_of_metrics() -> DataCollector:
    return DataCollector(model_reporters=REPORTERS, tables={"stations": STATION_COLUMNS})

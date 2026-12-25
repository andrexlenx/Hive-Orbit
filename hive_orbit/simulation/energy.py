"""How the energy of the Dyson ring is divided between the stations: one function for each rule.

A rule takes the energy of a tick and says how much of it each station receives.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .environment import Environment


def equal_parts(environment: Environment, energy: float) -> dict[int, float]:
    """The same for all the stations, whoever has built the collectors."""
    warehouses = environment.warehouses
    return {station: energy / len(warehouses) for station in warehouses}


def to_builders(environment: Environment, energy: float) -> dict[int, float]:
    """To each station, what its own collectors have gathered."""
    parts = dict.fromkeys(environment.warehouses, 0.0)
    collectors, yields = environment.engine.yields()
    total = float(yields.sum())
    if total > 0:
        for collector, part in zip(collectors.tolist(), yields.tolist(), strict=True):
            parts[environment.builders[collector]] += energy * part / total
    return parts

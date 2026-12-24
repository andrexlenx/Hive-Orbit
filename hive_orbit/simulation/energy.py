"""How the energy of the Dyson ring is divided between the stations: one function for each rule.

A rule takes the energy of a tick and says how much of it each station receives. To add one, such as
a rule that rewards who has built the collectors, `Environment.builders` tells whose they are.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .environment import Environment


def equal_parts(environment: Environment, energy: float) -> dict[int, float]:
    """The same for all the stations, whoever has built the collectors."""
    warehouses = environment.warehouses
    return {station: energy / len(warehouses) for station in warehouses}

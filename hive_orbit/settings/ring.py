"""The energy of the Dyson ring."""

from __future__ import annotations

from dataclasses import dataclass

from .fields import Group, number, switch


@dataclass(frozen=True)
class Ring(Group):
    collector_power: float = number(0.004, 0, 1, "energy/tick")  # of an open collector with two neighbours
    isolated_yield: float = number(0.7, 0, 1)  # share of it that a collector gathers without neighbours
    opening_ticks: int = number(120, 1, 10_000, "ticks")  # that a collector needs to open its panels
    shared: bool = switch(True)  # the energy goes to all the stations in equal parts, not to those that built the collectors

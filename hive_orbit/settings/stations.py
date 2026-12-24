"""What a MegaStation can do, and what it pays for what it builds."""

from __future__ import annotations

from dataclasses import dataclass

from .fields import Group, number, switch


@dataclass(frozen=True)
class Cost(Group):
    metal: float = number(1.0, 0, 1000)
    silicate: float = number(1.0, 0, 1000)
    energy: float = number(1.0, 0, 1000)  # to build it, without its first charge


@dataclass(frozen=True)
class Costs(Group):
    collector: Cost = Cost(1.0, 3.0, 1.0)
    miner: Cost = Cost(3.0, 1.0, 2.0)
    hauler: Cost = Cost(3.0, 1.0, 2.0)
    founder: Cost = Cost(12.0, 12.0, 5.0)


@dataclass(frozen=True)
class Stations(Group):
    unload_rate: float = number(0.05, 0.001, 100, "cargo/tick")
    recharge_rate: float = number(0.1, 0.001, 100, "energy/tick")
    costs: Costs = Costs()
    build_time: int = number(40, 0, 10_000, "ticks")  # in the bay, which is free again when the ship has left
    collector_charge: float = number(0.25, 0.01, 1)  # share of the battery with which a collector leaves
    founding: bool = switch(True)  # a station can found another one
    most_stations: int = number(4, 1, 4)
    founding_energy: float = number(20.0, 0, 1000, "energy")  # that the founder carries for the new station
    unfolding: int = number(120, 0, 10_000, "ticks")  # that it needs to open

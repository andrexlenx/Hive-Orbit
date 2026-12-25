"""What a MegaStation can do, and what it pays for what it builds."""

from __future__ import annotations

from dataclasses import dataclass

from .fields import Group, number, numbers, ordered, switch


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
class Upgrades(Group):
    """What a station pays to reach a level."""

    level_2: Cost = Cost(8.0, 8.0, 15.0)
    level_3: Cost = Cost(12.0, 12.0, 25.0)


@dataclass(frozen=True)
class Stations(Group):
    unload_rate: float = number(0.05, 0.001, 100, "cargo/tick")
    recharge_rate: float = number(0.1, 0.001, 100, "energy/tick")
    costs: Costs = Costs()
    build_time: int = number(40, 0, 10_000, "ticks")  # in the bay, which is free again when the ship has left
    collector_charge: float = number(0.25, 0.01, 1)  # share of the battery with which a collector leaves
    first_level: int = number(1, 1, 3)  # of the stations at the start: those founded later begin at 1
    last_level: int = number(3, 1, 3)  # that a station can reach, with more terminals and bays
    upgrades: Upgrades = Upgrades()
    upgrade_time: int = number(200, 0, 10_000, "ticks")  # in a bay, while the rest of the station works
    refit_time: int = number(120, 0, 10_000, "ticks")  # then the station is closed, once the ships have left
    yields: tuple[float, ...] = numbers((1.0, 1.25, 1.5), 0.01, 100)  # material that each level makes out of a unit of ore
    shared_stock: bool = switch(False)  # those at the start divide the initial stock, instead of having all of it each
    founding: bool = switch(True)  # a station can found another one
    most_stations: int = number(4, 1, 4)
    founding_energy: float = number(20.0, 0, 1000, "energy")  # that the founder carries for the new station
    founding_collectors: int = number(1, 1, 100)  # whose materials it carries too, so that the new station can start
    unfolding: int = number(120, 0, 10_000, "ticks")  # that it needs to open

    def __post_init__(self) -> None:
        ordered(self, "first_level", "last_level")

    @property
    def upgrading(self) -> bool:
        """Whether there are upgrades at all."""
        return self.last_level > self.first_level

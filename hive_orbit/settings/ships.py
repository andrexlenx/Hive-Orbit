"""What ships can do. Their shape comes from the drawings, and is in physics/scenario.py."""

from __future__ import annotations

from dataclasses import dataclass

from .fields import Group, number


@dataclass(frozen=True)
class Hull(Group):
    """Lengths are at world scale 1."""

    empty_mass: float = number(1.0, 0.1, 10)
    capacity: float = number(1.0, 0.5, 100, "cargo")
    thrust: float = number(0.01, 0.002, 0.1)
    energy_capacity: float = number(6.0, 1, 1000, "energy")


@dataclass(frozen=True)
class EmptyHull(Group):
    """Of a ship that carries nothing."""

    empty_mass: float = number(1.0, 0.1, 10)
    thrust: float = number(0.01, 0.002, 0.1)
    energy_capacity: float = number(6.0, 1, 1000, "energy")


@dataclass(frozen=True)
class Ships(Group):
    miner: Hull = Hull(1.0, 2.0, 0.01, 6.0)
    hauler: Hull = Hull(1.0, 4.0, 0.0167, 12.0)
    collector: EmptyHull = EmptyHull(1.0, 0.01, 6.0)
    founder: EmptyHull = EmptyHull(4.0, 0.02, 12.0)
    energy_per_impulse: float = number(1.0, 0.01, 10)  # energy spent for each unit of mass times delta-v
    communication_radius: float = number(25.0, 0, 1000)  # at world scale 1
    transfer_efficiency: float = number(0.6, 0.01, 1)  # share of the energy given to another ship that arrives
    gear_ticks: int = number(20, 1, 500, "ticks")  # that a miner needs to put out its legs and its drill
    fault_rate: float = number(0.0, 0, 0.1)  # chance per tick that the battery of a ship on a trip leaks

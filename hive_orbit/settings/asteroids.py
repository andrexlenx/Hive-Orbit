"""The belt and what it is made of."""

from __future__ import annotations

from dataclasses import dataclass

from .fields import Group, InvalidSetting, number, ordered

MATERIALS = ("metal", "silicate")


@dataclass(frozen=True)
class SpectralClass(Group):
    """What everybody can tell of an asteroid from its colour."""

    share: float = number(1.0, 0, 1000)  # of the asteroids, in comparison with the other classes
    metal: float = number(0.5, 0, 1)  # share of the ore: the rest is silicate
    poorest: float = number(0.1, 0.01, 10)  # grade of the deposits
    richest: float = number(1.0, 0.01, 10)

    def __post_init__(self) -> None:
        ordered(self, "poorest", "richest")


@dataclass(frozen=True)
class Asteroids(Group):
    count: int = number(90, 1, 400)
    smallest: float = number(0.7, 0.5, 5)  # radius at world scale 1
    largest: float = number(2.1, 0.5, 5)
    sites_per_radius: float = number(1.5, 0.5, 5)  # drilling sites, for each unit of the radius at world scale 1
    ore_per_area: float = number(18.0, 0.1, 1000)  # of a deposit, for each unit of the squared radius at world scale 1
    rarity: float = number(3.0, 0.1, 20)  # of the rich deposits: 1 makes all grades equally likely
    c: SpectralClass = SpectralClass(0.5, 0.4, 0.05, 0.5)
    s: SpectralClass = SpectralClass(0.3, 0.2, 0.1, 1.0)
    m: SpectralClass = SpectralClass(0.2, 0.9, 0.1, 1.0)

    def __post_init__(self) -> None:
        ordered(self, "smallest", "largest")
        if not any(c.share for c in self.classes.values()):
            raise InvalidSetting("no spectral class has a share of the asteroids")

    @property
    def classes(self) -> dict[str, SpectralClass]:
        return {"C": self.c, "S": self.s, "M": self.m}

    def grade(self, c: SpectralClass, chance: float) -> float:
        """Of a deposit, from a number drawn between 0 and 1."""
        return c.poorest + (c.richest - c.poorest) * chance**self.rarity

    def expected_grade(self, c: SpectralClass) -> float:
        return c.poorest + (c.richest - c.poorest) / (1 + self.rarity)


@dataclass(frozen=True)
class Mining(Group):
    dig_rate: float = number(0.01, 0.0001, 1, "cargo/tick")  # from an untouched deposit of grade 1
    dig_cost: float = number(0.4, 0.001, 10, "energy/cargo")

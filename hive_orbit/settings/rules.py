"""Every number that the agents and their environment use. Experiments change some of them.

Batteries and holds are given as shares, so that the rules hold for any hull.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from hive_orbit.physics.scenario import SCENARIO_DIR

MATERIALS = ("metal", "silicate")


@dataclass(frozen=True)
class SpectralClass:
    """What everybody can tell of an asteroid from its colour."""

    metal: float  # share of the ore: the rest is silicate
    grades: tuple[float, float]  # the poorest and the richest that exist


@dataclass(frozen=True)
class Product:
    metal: float
    silicate: float
    energy: float  # to build it, without its first charge


@dataclass(frozen=True)
class Rules:
    # deposits
    classes: dict[str, SpectralClass] = field(default_factory=lambda: {
        "C": SpectralClass(0.4, (0.05, 0.5)),
        "S": SpectralClass(0.2, (0.1, 1.0)),
        "M": SpectralClass(0.9, (0.1, 1.0)),
    })
    rarity: float = 3.0  # of the rich deposits: 1 makes all grades equally likely
    dig_rate: float = 0.01  # cargo per tick from an untouched deposit of grade 1
    ore_per_area: float = 18.0  # of a deposit, for each unit of the squared radius at world scale 1
    dig_cost: float = 0.4  # energy for a unit of cargo

    # news about the sites
    news_lifetime: float = 6000.0  # ticks after which a grade weighs 1/e
    waiting_lifetime: float = 1500.0  # the same for the cargo that waits at a site
    waiting_expiry: int = 2500  # ticks after which a hauler no longer trusts it
    beacon_interval: int = 100
    report_interval: int = 100
    report_sites: int = 8
    near: float = 60.0  # distance at world scale 1 that halves the appeal of a site
    candidates: int = 3  # sites whose trip is estimated before a choice

    # trips
    paces: tuple[float, ...] = (0.6, 0.4, 0.3, 0.2)
    home_paces: tuple[float, ...] = (0.4, 0.3, 0.2)
    rescue_pace: float = 0.4
    collector_pace: float = 0.6
    margin: float = 1.1  # energy asked for a trip, as a multiple of the estimate
    retry: int = 20  # ticks before asking again for something that is not possible now
    fault_rate: float = 0.0  # chance per tick that the battery of a ship on a trip leaks

    # miner
    explore_threshold: tuple[float, float] = (0.1, 0.3)  # each miner has its own
    exploit_exponent: float = 3.0
    miner_reserve: float = 1 / 3  # share of the battery left when it reaches a site
    call_ahead: int = 250  # ticks before the hold is full
    call_interval: int = 40
    recharge_below: float = 0.58  # share of the battery: 3.5 out of 6
    self_delivery: int = 600  # ticks with a full hold and no offers before it goes home by itself
    poor: float = 0.45  # a site is left when it yields less than this share of the average one...
    poorest: float = 0.02  # ...or than this, grade times remaining share
    home_margin: float = 1.15  # it goes home when its energy falls to this multiple of the trip...
    home_spare: float = 0.2  # ...plus this

    # hauler
    hauler_reserve: float = 0.275  # 3.3 out of 12
    smallest_pickup: float = 0.5
    loading: int = 40  # ticks spent beside a miner
    full_enough: float = 0.75  # share of the hold with which it goes home
    patience: int = 400  # ticks without contracts...
    patient_load: float = 0.4  # ...after which it goes home with this share of the hold, or tries elsewhere
    long_queue: int = 4  # ships at the station with which it only goes home when full enough

    # contracts
    transport: bool = True  # without it, each miner carries its own cargo
    beacons: bool = True
    reports: bool = True
    call_deadline: int = 5
    proposal_life: int = 12
    contract_margin: float = 1.2  # a contract lapses after this multiple of the time promised...
    contract_spare: int = 50  # ...plus this
    rescue_interval: int = 50  # between two calls for help...
    longest_rescue_interval: int = 400  # ...which grow apart up to this while nobody accepts
    share_cargo: bool = True  # a hauler can hand its cargo to the ship it helps, and go on collecting

    # choice of a station
    turn: float = 95.0  # ticks that each ship in the queue is expected to add to the wait
    queue_lifetime: float = 1500.0  # ticks after which the news of a queue weighs 1/e

    # station
    stock: dict[str, float] = field(default_factory=lambda: {"metal": 6.0, "silicate": 10.0, "energy": 150.0})  # shared by all
    stock_target: dict[str, float] = field(default_factory=lambda: {"metal": 12.0, "silicate": 24.0})
    need_interval: int = 50
    assignment_life: int = 120
    urgent_energy: float = 0.5  # below it, a ship goes first
    waiting_scale: float = 500.0  # ticks in the queue worth as much as a full hold
    unload_rate: float = 0.05
    recharge_rate: float = 0.1
    longest_service: int = 400  # ticks, if the ship can leave with...
    enough_charge: float = 0.67  # ...this share of the battery
    products: dict[str, Product] = field(default_factory=lambda: {
        "collector": Product(1, 3, 1.0), "miner": Product(3, 1, 2.0), "hauler": Product(3, 1, 2.0),
        "founder": Product(12, 12, 5.0),
    })
    collector_charge: float = 0.25  # share of the battery with which a collector leaves
    energy_reserve: float = 12.0  # building a ship never leaves less than this for the others
    invest: bool = True  # with the materials for a collector, its energy comes before the recharges
    build_time: int = 40  # ticks in the bay: the next ship can be started as soon as this one has left
    first_build: int = 300
    goal_life: int = 1500  # ticks after which a goal that cannot be built is dropped
    stimulus_gain: float = 0.1
    stimulus_drop: float = 0.7  # after a ship of that kind is built
    thresholds: dict[str, float] = field(default_factory=lambda: {
        "collector": 0.3, "miner": 0.6, "hauler": 0.6, "founder": 4.0})
    least_collector_stimulus: float = 0.35
    crowd: float = 1.5  # ships in the queue that halve the wish for another one
    energy_short: float = 0.3  # how much the ships weigh while more energy leaves than arrives

    # new stations: each one decides by itself, because it pays by itself
    founding: bool = True
    most_stations: int = 4
    founding_queue: float = 2.5  # ships in its queue, smoothed, from which a station thinks of founding another
    founding_slots: int = 20  # with fewer free slots in the ring, a new station would come too late
    founding_pause: int = 3000  # ticks after a founding before the next one, to see what changes
    founding_life: int = 4000  # as `goal_life`: a founder costs more than the others
    founding_energy: float = 20.0  # that the founder carries for the new station
    founder_paces: tuple[float, ...] = (0.6, 0.4, 0.3)
    unfolding: int = 120  # ticks that it needs to open

    # arcs of the ring, when there is more than one station
    arc_slots: int = 6
    arc_deadline: int = 5  # ticks to answer

    # collector
    slots_compared: int = 4
    compactness: float = 8.0  # added to the weight of a slot for each neighbour

    def grade(self, c: SpectralClass, chance: float) -> float:
        """Of a deposit, from a number drawn between 0 and 1."""
        low, high = c.grades
        return low + (high - low) * chance**self.rarity

    def expected_grade(self, c: SpectralClass) -> float:
        low, high = c.grades
        return low + (high - low) / (1 + self.rarity)

    def contract_life(self, promised: int) -> int:
        """Ticks to wait for somebody who has promised to arrive in some ticks."""
        return int(self.contract_margin * promised) + self.contract_spare


def load_rules(scenario: str, **changes: Any) -> Rules:
    """The rules for a scenario: the usual ones, with what its file changes under "agents"."""
    d = json.loads((SCENARIO_DIR / f"{scenario}.json").read_text(encoding="utf-8"))
    return Rules(**{**d.get("agents", {}), **changes})

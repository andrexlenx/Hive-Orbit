"""How the agents decide. Batteries and holds are given as shares, so that the rules hold for any hull."""

from __future__ import annotations

from dataclasses import dataclass

from .fields import Group, number, numbers, ordered, switch

TICKS = 100_000  # the longest time that makes sense


@dataclass(frozen=True)
class News(Group):
    """What agents hear, and how long they trust it."""

    lifetime: float = number(6000.0, 1, TICKS, "ticks")  # after which a grade weighs 1/e
    waiting_lifetime: float = number(1500.0, 1, TICKS, "ticks")  # the same for the cargo that waits at a site
    waiting_expiry: int = number(2500, 0, TICKS, "ticks")  # after which a hauler no longer trusts it
    queue_lifetime: float = number(1500.0, 1, TICKS, "ticks")  # after which the news of a queue weighs 1/e
    beacons: bool = switch(True)
    beacon_interval: int = number(100, 1, TICKS, "ticks")
    reports: bool = switch(True)
    report_interval: int = number(100, 1, TICKS, "ticks")
    report_sites: int = number(8, 1, 100)
    marks: bool = switch(True)  # a hauler that waits at an asteroid leaves a mark that keeps the others away
    mark_lifetime: float = number(800.0, 1, TICKS, "ticks")  # in which a mark evaporates to 1/e


@dataclass(frozen=True)
class Trips(Group):
    near: float = number(60.0, 1, 10_000)  # distance at world scale 1 that halves the appeal of a site
    candidates: int = number(3, 1, 20)  # sites whose trip is estimated before a choice
    paces: tuple[float, ...] = numbers((0.6, 0.4, 0.3, 0.2), 0.05, 1)
    home_paces: tuple[float, ...] = numbers((0.4, 0.3, 0.2), 0.05, 1)
    margin: float = number(1.1, 1, 10)  # energy asked for a trip, as a multiple of the estimate
    home_margin: float = number(1.15, 1, 10)  # a ship goes home when its energy falls to this multiple of the trip...
    home_spare: float = number(0.2, 0, 100, "energy")  # ...plus this
    retry: int = number(20, 1, TICKS, "ticks")  # before asking again for something that is not possible now
    turn: float = number(95.0, 0, TICKS, "ticks")  # that each ship in the queue is expected to add to the wait, with two terminals


@dataclass(frozen=True)
class Miner(Group):
    explore_threshold: tuple[float, float] = numbers((0.1, 0.3), 0.001, 10)  # each miner has its own, between these
    exploit_exponent: float = number(3.0, 0, 20)
    reserve: float = number(1 / 3, 0, 1)  # share of the battery left when it reaches a site
    call_ahead: int = number(250, 0, TICKS, "ticks")  # before the hold is full
    call_interval: int = number(40, 1, TICKS, "ticks")
    recharge_below: float = number(0.58, 0, 1)  # share of the battery: 3.5 out of 6
    self_delivery: int = number(600, 0, TICKS, "ticks")  # with a full hold and no offers before it goes home by itself
    poor: float = number(0.45, 0, 1)  # a site is left when it yields less than this share of the average one...
    poorest: float = number(0.02, 0, 10)  # ...or than this, grade times remaining share


@dataclass(frozen=True)
class Hauler(Group):
    follow_threshold: tuple[float, float] = numbers((0.3, 0.7), 0.001, 10)  # each hauler has its own, between these
    reserve: float = number(0.275, 0, 1)  # 3.3 out of 12
    smallest_pickup: float = number(0.5, 0.01, 100, "cargo")
    loading: int = number(40, 0, TICKS, "ticks")  # spent beside a miner
    full_enough: float = number(0.75, 0.01, 1)  # share of the hold with which it goes home
    patience: int = number(400, 0, TICKS, "ticks")  # without contracts...
    patient_load: float = number(0.4, 0, 1)  # ...after which it goes home with this share of it, or tries elsewhere
    long_queue: int = number(4, 0, 1000)  # ships at the station with which it only goes home when full enough
    share_cargo: bool = switch(True)  # it can hand its cargo to the ship it helps, and go on collecting
    ship_value: float = number(1.0, 0, 1000, "energy")  # what a recovered ship is worth
    rescue_pace: float = number(0.4, 0.05, 1)


@dataclass(frozen=True)
class Contracts(Group):
    transport: bool = switch(True)  # without it, each miner carries its own cargo
    call_deadline: int = number(5, 1, 1000, "ticks")
    proposal_life: int = number(12, 1, 1000, "ticks")
    margin: float = number(1.2, 1, 10)  # a contract lapses after this multiple of the time promised...
    spare: int = number(50, 0, TICKS, "ticks")  # ...plus this
    rescue_interval: int = number(50, 1, TICKS, "ticks")  # between two calls for help...
    longest_rescue_interval: int = number(400, 1, TICKS, "ticks")  # ...which grow apart up to this while nobody accepts

    def __post_init__(self) -> None:
        ordered(self, "rescue_interval", "longest_rescue_interval")

    def life(self, promised: int) -> int:
        """Ticks to wait for somebody who has promised to arrive in some ticks."""
        return int(self.margin * promised) + self.spare


@dataclass(frozen=True)
class Materials(Group):
    metal: float = number(1.0, 0.1, 1_000_000)
    silicate: float = number(1.0, 0.1, 1_000_000)


@dataclass(frozen=True)
class Thresholds(Group):
    """The stimulus at which a goal is chosen half of the times, before the goals are compared."""

    collector: float = number(0.3, 0.001, 1000)
    miner: float = number(0.6, 0.001, 1000)
    hauler: float = number(0.6, 0.001, 1000)
    upgrade: float = number(0.25, 0.001, 1000)  # share of its cost that an upgrade gives back in 1000 ticks
    founder: float = number(4.0, 0.001, 1000)


@dataclass(frozen=True)
class Station(Group):
    stock_target: Materials = Materials(12.0, 24.0)  # with this in the warehouse, it needs nothing
    need_interval: int = number(50, 1, TICKS, "ticks")
    # terminals
    assignment_life: int = number(120, 1, TICKS, "ticks")
    urgent_energy: float = number(0.5, 0, 1000, "energy")  # below it, a ship goes first
    waiting_scale: float = number(500.0, 1, TICKS, "ticks")  # in the queue worth as much as a full hold
    longest_service: int = number(400, 0, TICKS, "ticks")  # if the ship can leave with...
    enough_charge: float = number(0.67, 0, 1)  # ...this share of the battery
    # production
    energy_reserve: float = number(12.0, 0, 100_000, "energy")  # that building a ship always leaves for the others
    invest: bool = switch(True)  # with the materials for a collector, its energy comes before the recharges
    first_build: int = number(300, 0, TICKS, "ticks")
    goal_life: int = number(1500, 1, TICKS, "ticks")  # after which a goal that cannot be built is dropped
    stimulus_gain: float = number(0.1, 0, 1)
    stimulus_drop: float = number(0.7, 0, 1)  # after a ship of that kind is built
    thresholds: Thresholds = Thresholds()
    least_collector_stimulus: float = number(0.35, 0.001, 1)
    crowd: float = number(1.5, 0.01, 1000)  # ships in the queue that halve the wish for another one
    energy_short: float = number(0.3, 0, 1)  # how much the ships weigh while more energy leaves than arrives
    # the next level of the station
    upgrade_return: float = number(1.5, 0, 1000)  # an upgrade must give back this multiple of its cost before the ring is full
    upgrade_pause: int = number(1500, 0, TICKS, "ticks")  # after one before the next
    upgrade_life: int = number(4000, 1, TICKS, "ticks")  # as `goal_life`: it costs more than the ships
    # new stations: each one decides by itself, because it pays by itself
    founding_queue: float = number(2.5, 0, 1000)  # ships in its queue, smoothed, from which it thinks of another station...
    # ...unless stations can upgrade: then it does so at the last level, from this share of its terminals in use.
    # The ships in the queue count too, so it can be more than 1
    founding_load: float = number(0.75, 0, 100)
    founding_slots: int = number(20, 0, 10_000)  # with fewer free slots in the ring, a new station would come too late
    founding_pause: int = number(3000, 0, TICKS, "ticks")  # after a founding before the next one, to see what changes
    founding_life: int = number(4000, 1, TICKS, "ticks")  # as `goal_life`: a founder costs more than the others


@dataclass(frozen=True)
class Arcs(Group):
    """Of the ring, when there is more than one station."""

    slots: int = number(6, 1, 1000)
    deadline: int = number(5, 1, 1000, "ticks")  # to answer


@dataclass(frozen=True)
class Collector(Group):
    pace: float = number(0.6, 0.05, 1)
    slots_compared: int = number(4, 1, 100)
    compactness: float = number(8.0, 0, 1000)  # added to the weight of a slot for each neighbour


@dataclass(frozen=True)
class Founder(Group):
    paces: tuple[float, ...] = numbers((0.6, 0.4, 0.3), 0.05, 1)


@dataclass(frozen=True)
class Behaviour(Group):
    news: News = News()
    trips: Trips = Trips()
    contracts: Contracts = Contracts()
    miner: Miner = Miner()
    hauler: Hauler = Hauler()
    collector: Collector = Collector()
    founder: Founder = Founder()
    station: Station = Station()
    arcs: Arcs = Arcs()

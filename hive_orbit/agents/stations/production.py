"""What a station builds: it chooses a goal with a response threshold for each, saves for it, and
builds it in its bay."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from hive_orbit.physics.places.docking import FREE

if TYPE_CHECKING:
    from .station import Station


@dataclass
class Work:
    """A ship under construction in the bay."""

    hull: str
    charge: float  # energy with which it leaves
    end: int
    site: int = -1  # where a founder will go


class Production:
    def __init__(self, station: Station) -> None:
        self.station = station
        self.settings, self.behaviour = station.settings.stations, station.behaviour.station
        self.stimuli = {"miner": 0.2, "hauler": 0.2}  # how much each kind of ship seems to be missing
        self.goal: str | None = None  # what it is saving for
        self.goal_since = 0
        self.work: Work | None = None
        self.built: Counter[str] = Counter()  # ships so far, by hull
        self.income, self.expense = 0.0, 0.0  # energy per tick, smoothed
        self._received, self._recharged = 0.0, 0.0  # at the last measure

    @property
    def progress(self) -> float:
        """Of the ship under construction, from 0 to 1."""
        if self.work is None:
            return 0.0
        return min(1 - (self.work.end - self.station.tick) / max(self.settings.build_time, 1), 1.0)

    # --- what it knows -------------------------------------------------------------------------

    def look_at_cargo(self, ship: int) -> None:
        """What arrives tells what is missing: haulers with an empty hold that ore is scarce,
        miners with a full one that nobody collects it."""
        engine = self.station.engine
        hull = engine.ships.hull[ship]
        load = engine.cargo(ship) / engine.scenario.hulls[hull].capacity
        kind, seen = ("miner", 1 - load) if hull == "hauler" else ("hauler", load)
        self.stimuli[kind] += self.behaviour.stimulus_gain * (seen - self.stimuli[kind])

    def measure_energy(self) -> None:
        w, n = self.station.warehouse, self.behaviour.need_interval
        gain = 0.05
        self.income += gain * ((w.received - self._received) / n - self.income)
        self.expense += gain * ((w.recharged - self._recharged) / n - self.expense)
        self._received, self._recharged = w.received, w.recharged

    # --- what to build -------------------------------------------------------------------------

    def responses(self) -> dict[str, float]:
        """How likely each goal is, before they are compared: a response threshold for each.
        The queue holds back the other ships: one more would only make it longer."""
        b, crowd = self.behaviour, self.station.terminals.crowd
        ring = self.station.engine.ring
        stimuli = {"collector": 0.0, **self.stimuli}
        coming = self.work is not None and self.work.hull == "collector"  # it has no slot yet
        if ring is None or len(ring.free()) <= coming:
            return {k: 0.0 for k in stimuli}  # nothing left to build for
        if crowd >= b.founding_queue and self.station.founding.possible():
            stimuli["founder"] = crowd
        stimuli["collector"] = max(b.least_collector_stimulus, 1 - self.income / max(self.expense, 1e-6))
        out = {k: s**2 / (s**2 + b.thresholds[k] ** 2) for k, s in stimuli.items()}
        for kind in self.stimuli:
            out[kind] /= 1 + (crowd / b.crowd) ** 2
            if self.income < self.expense:
                out[kind] *= b.energy_short
        return out

    def cost(self, goal: str) -> tuple[np.ndarray, float, float]:
        """Materials, energy and, included in it, the charge with which the ship leaves."""
        s, product = self.settings, self.settings.costs[goal]
        charge = self.station.engine.scenario.hulls[goal].energy_capacity
        if goal == "collector":
            charge *= s.collector_charge
        energy = product.energy + charge + (s.founding_energy if goal == "founder" else 0.0)
        return np.array([product.metal, product.silicate]), energy, charge

    def step(self) -> None:
        """One ship at a time: the bay is busy from the first tick of work until the ship leaves.
        In the meantime the station can already save for the next one."""
        station, b = self.station, self.behaviour
        if self.work is not None and station.tick >= self.work.end:
            self._launch()
        if station.tick < b.first_build:
            return
        if self.goal is None:
            self._choose()
            return
        warehouse, founder = station.warehouse, self.goal == "founder"
        materials, energy, charge = self.cost(self.goal)
        ready, first = bool(np.all(warehouse.stock >= materials)), b.invest and self.goal == "collector"
        warehouse.saved = energy if ready and first else 0.0
        affordable = warehouse.energy >= energy + (0.0 if first else b.energy_reserve)
        if ready and affordable and self.work is None and station.harbor.bay == FREE:
            if self.goal == "collector" and not station.arcs.ready():
                return  # the other stations have not agreed yet
            if founder and not station.founding.possible():
                self.goal = None
                return
            self.work = Work(self.goal, charge, station.tick + self.settings.build_time)
            if founder:
                self.work.site = station.founding.keep_place()
            warehouse.saved = 0.0
            warehouse.spend(materials, energy)
            if self.goal in self.stimuli:
                self.stimuli[self.goal] *= b.stimulus_drop
            self.goal = None
        elif station.tick - self.goal_since > (b.founding_life if founder else b.goal_life):
            self.goal, warehouse.saved = None, 0.0
            if self.work is None:
                station.arcs.withdraw()

    def _choose(self) -> None:
        response = self.responses()
        total = sum(response.values())
        if total > 0:
            chances = np.array(list(response.values())) / total
            self.goal = str(self.station.model.rng.choice(list(response), p=chances))
            self.goal_since = self.station.tick

    def _launch(self) -> None:
        """The ship is ready: its agent takes over."""
        station, work = self.station, self.work
        ship = station.engine.build(station.body, work.hull, work.charge)
        if ship is None:
            return  # somebody is passing too close to the bay
        self.work = None
        station.model.add_ship(ship)
        self.built[work.hull] += 1
        if work.hull == "collector":
            station.environment.builders[ship] = station.body
            station.arcs.assign(ship)
        elif work.hull == "founder":
            station.founding.send_off(ship, work.site)

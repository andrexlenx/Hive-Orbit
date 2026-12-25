"""What a station builds: it chooses a goal with a response threshold for each, saves for it, and
builds it in one of its bays. A goal is a ship, or its own next level."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from hive_orbit.physics.places.docking import FREE

from .founding import supplies

if TYPE_CHECKING:
    from .station import Station


@dataclass
class Work:
    """A ship under construction in a bay, or the parts of the next level."""

    what: str  # the goal: a hull, or "upgrade"
    charge: float  # energy with which the ship leaves
    start: int
    end: int
    site: int = -1  # where a founder will go


class Production:
    def __init__(self, station: Station) -> None:
        self.station = station
        self.settings, self.behaviour = station.settings.stations, station.behaviour.station
        self.stimuli = {"miner": 0.2, "hauler": 0.2}  # how much each kind of ship seems to be missing
        self.goal: str | None = None  # what it is saving for
        self.goal_since = 0
        self.works: dict[int, Work] = {}  # by bay
        self.built: Counter[str] = Counter()  # ships so far, by hull
        self.income, self.expense = 0.0, 0.0  # energy per tick, smoothed
        self._received, self._recharged = 0.0, 0.0  # at the last measure

    def progress(self, work: Work) -> float:
        """From 0 to 1."""
        return min((self.station.tick - work.start) / max(work.end - work.start, 1), 1.0)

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

    @property
    def starting(self) -> bool:
        """Whether it still needs a first collector before anything else. A new station brings the materials
        for it, and where each one only has the energy of its own collectors, it would have no other source."""
        env, body = self.station.environment, self.station.body
        return ((not self.station.settings.ring.shared or body not in env.first_stations)
                and all(w.what != "collector" for w in self.works.values()) and not env.has_collectors(body))

    def responses(self) -> dict[str, float]:
        """How likely each goal is, before they are compared: a response threshold for each.
        The queue holds back the other ships: one more would only make it longer. Without the energy for
        a goal, it is not considered: only a collector always is, because it costs little and brings more."""
        b, crowd = self.behaviour, self.station.terminals.crowd
        ring = self.station.engine.ring
        stimuli = {"collector": 0.0, **self.stimuli}
        coming = sum(w.what == "collector" for w in self.works.values())  # they have no slot yet
        if ring is None or len(ring.free()) <= coming:
            return {k: 0.0 for k in stimuli}  # nothing left to build for
        if self.starting:
            return {**{k: 0.0 for k in stimuli}, "collector": 1.0}
        stimuli["upgrade"], stimuli["founder"] = self.station.upgrading.stimulus(), self.station.founding.stimulus()
        stimuli["collector"] = max(b.least_collector_stimulus, 1 - self.income / max(self.expense, 1e-6))
        out = {k: s**2 / (s**2 + b.thresholds[k] ** 2) for k, s in stimuli.items()}
        for kind in self.stimuli:
            out[kind] /= 1 + (crowd / b.crowd) ** 2
            if self.income < self.expense:
                out[kind] *= b.energy_short
            if not self.has_energy(kind):
                out[kind] = 0.0
        return out

    def cost(self, goal: str) -> tuple[np.ndarray, float, float]:
        """Materials, energy and, included in it, the charge with which the ship leaves."""
        s = self.settings
        if goal == "upgrade":
            product = s.upgrades[f"level_{self.station.upgrading.level + 1}"]
            return np.array([product.metal, product.silicate]), product.energy, 0.0
        product = s.costs[goal]
        charge = self.station.engine.scenario.hulls[goal].energy_capacity
        if goal == "collector":
            charge *= s.collector_charge
        materials, energy = np.array([product.metal, product.silicate]), product.energy + charge
        if goal == "founder":
            more, power = supplies(self.station.settings, self.station.engine.scenario.hulls["collector"].energy_capacity)
            materials, energy = materials + more, energy + power
        return materials, energy, charge

    def has_energy(self, goal: str) -> bool:
        """Whether it could pay the energy now. While a station saves for something else it builds no
        collectors, so it cannot count on more: without this check, it would wait for thousands of ticks."""
        return self.station.warehouse.energy >= self.cost(goal)[1] + self.behaviour.energy_reserve

    def step(self) -> None:
        """One ship at a time in each bay, which is busy from the first tick of work until the ship leaves.
        In the meantime the station can already save for the next one."""
        station, b = self.station, self.behaviour
        for bay, work in list(self.works.items()):
            if station.tick < work.end:
                continue
            if work.what == "upgrade":
                del self.works[bay]
                station.upgrading.close()
            else:
                self._launch(bay, work)
        warehouse, starting = station.warehouse, self.starting
        kept = self.cost("collector")[1] if starting else 0.0  # from the recharges, even before it has the materials
        if starting:
            warehouse.saved = kept
        if station.tick < b.first_build or station.upgrading.closed:
            return
        if self.goal not in (None, "collector") and (starting or not self.has_energy(self.goal)):
            self.goal = None  # the recharges have used it in the meantime
        if self.goal is None:
            self._choose()
            return
        founder, upgrade = self.goal == "founder", self.goal == "upgrade"
        materials, energy, charge = self.cost(self.goal)
        ready, first = bool(np.all(warehouse.stock >= materials)), (b.invest or starting) and self.goal == "collector"
        warehouse.saved = energy if ready and first else kept
        affordable = warehouse.energy >= energy + (0.0 if first else b.energy_reserve)
        bay = next((k for k, ship in enumerate(station.harbor.bays.tolist()) if ship == FREE and k not in self.works), None)
        if ready and affordable and bay is not None:
            if self.goal == "collector" and not station.arcs.ready():
                return  # the other stations have not agreed yet
            if founder and not station.founding.possible():
                self.goal = None
                return
            time = self.settings.upgrade_time if upgrade else self.settings.build_time
            work = self.works[bay] = Work(self.goal, charge, station.tick, station.tick + time)
            if founder:
                work.site = station.founding.keep_place()
            warehouse.saved = 0.0
            warehouse.spend(materials, energy)
            if self.goal in self.stimuli:
                self.stimuli[self.goal] *= b.stimulus_drop
            self.goal = None
        elif station.tick - self.goal_since > (b.founding_life if founder else b.upgrade_life if upgrade else b.goal_life):
            self.goal, warehouse.saved = None, kept
            if all(w.what != "collector" for w in self.works.values()):  # it would need the arc
                station.arcs.withdraw()

    def _choose(self) -> None:
        response = self.responses()
        total = sum(response.values())
        if total > 0:
            chances = np.array(list(response.values())) / total
            self.goal = str(self.station.model.rng.choice(list(response), p=chances))
            self.goal_since = self.station.tick

    def _launch(self, bay: int, work: Work) -> None:
        """The ship is ready: its agent takes over."""
        station = self.station
        ship = station.engine.build(station.body, work.what, work.charge, bay)
        if ship is None:
            return  # somebody is passing too close to the bay
        del self.works[bay]
        station.model.add_ship(ship)
        self.built[work.what] += 1
        if work.what == "collector":
            station.environment.builders[ship] = station.body
            station.arcs.assign(ship)
        elif work.what == "founder":
            station.founding.send_off(ship, work.site)

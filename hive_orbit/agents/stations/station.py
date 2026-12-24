"""MegaStation: it manages what it owns, that is terminals, warehouse and bay. It gives no orders
to the ships and does not know where they are. With the other stations it agrees on the arcs of
the Dyson ring."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from hive_orbit.agents.agent import FipaAgent
from hive_orbit.agents.messages.acl import Message, Performative, Protocol
from hive_orbit.agents.messages.ontology import Because, Content, Dock, Found, Need, Reason, Terminal
from hive_orbit.physics.places.docking import FREE
from hive_orbit.settings.asteroids import MATERIALS

from .arcs import Arcs

if TYPE_CHECKING:
    from hive_orbit.simulation.model import HiveOrbit


STATION_NAME = "MegaStation"  # followed by a number, from the second one on


@dataclass
class Request:
    message: Message
    ship: int
    action: Dock
    tick: int


@dataclass
class Assignment:
    request: Request
    expiry: int


@dataclass
class Work:
    """A ship under construction in the bay."""

    hull: str
    charge: float  # energy with which it leaves
    end: int
    site: int = -1  # where a founder will go


class Station(FipaAgent):
    def __init__(self, model: HiveOrbit, body: int) -> None:
        super().__init__(model, model.engine.bodies.bodies[body].name)
        self.body = body
        self.warehouse = self.environment.warehouses[body]
        self.arcs = Arcs(self)
        self.queue: list[Request] = []
        self.assigned: dict[int, Assignment] = {}  # by terminal
        self.stimuli = {"miner": 0.2, "hauler": 0.2}  # how much each kind of ship seems to be missing
        self.goal: str | None = None  # what it is saving for
        self.goal_since = 0
        self.built: Counter[str] = Counter()  # ships so far, by hull
        self.waited = 0  # length of the queue, added up tick after tick
        self.work: Work | None = None
        self.last_founding = -self.behaviour.station.founding_pause  # by any station, as far as it knows
        self.crowd = 0.0  # ships in the queue, smoothed
        self.income, self.expense = 0.0, 0.0  # energy per tick, smoothed
        self._received, self._recharged = 0.0, 0.0  # at the last measure

    @property
    def harbor(self):
        return self.engine.harbors[self.body]

    @property
    def progress(self) -> float:
        """Of the ship under construction, from 0 to 1."""
        time = max(self.settings.stations.build_time, 1)
        return 0.0 if self.work is None else min(1 - (self.work.end - self.tick) / time, 1.0)

    def need(self) -> Need:
        stock = self.warehouse.stock
        target = np.array([self.behaviour.station.stock_target[m] for m in MATERIALS])
        return Need(self.name, *np.clip(1 - stock / target, 0, 1).tolist(), len(self.queue), self.tick)

    def perceive(self) -> None:
        super().perceive()
        for e in self.events:
            if e.kind == "docking":
                self._look_at_cargo(e.ship)
        self.events = []

    def hear(self, content: Content) -> None:
        """Another station is founding one: that is enough for now."""
        if isinstance(content, Found):
            self.last_founding = self.tick
            if self.goal == "founder":
                self.goal = None

    def _look_at_cargo(self, ship: int) -> None:
        """What arrives tells what is missing: haulers with an empty hold that ore is scarce,
        miners with a full one that nobody collects it."""
        hull = self.engine.ships.hull[ship]
        load = self.engine.cargo(ship) / self.engine.scenario.hulls[hull].capacity
        kind, seen = ("miner", 1 - load) if hull == "hauler" else ("hauler", load)
        self.stimuli[kind] += self.behaviour.station.stimulus_gain * (seen - self.stimuli[kind])

    def act(self) -> None:
        for m, content in self.mail:
            self._answer(m, content)
        self._assign_terminals()
        self.waited += len(self.queue)
        self.arcs.step()
        if self.tick % self.behaviour.station.need_interval == 0:
            self._measure_energy()
            listeners = self.model.near_station(self)
            if listeners:
                self.send(Performative.INFORM, listeners, self.need())
        self._build()

    # --- terminals -----------------------------------------------------------------------------

    def _answer(self, m: Message, content: Content) -> None:
        if m.performative == Performative.NOT_UNDERSTOOD:
            return
        if m.protocol == Protocol.PROPOSE:
            self.arcs.handle(m, content)
        elif m.protocol != Protocol.REQUEST or not isinstance(content, Dock):
            self.not_understood(m)
        elif m.performative == Performative.CANCEL:
            self.queue = [r for r in self.queue if r.message.conversation_id != m.conversation_id]
        elif m.performative != Performative.REQUEST:
            self.not_understood(m)
        elif content.station != self.name or self.harbor.slot_of(self.model.ship_of(m.sender)) is None:
            self.reply(m, Performative.REFUSE, Because(Reason.NO_ROUTE))
        else:
            self.queue = [r for r in self.queue if r.message.sender != m.sender]
            self.queue.append(Request(m, self.model.ship_of(m.sender), content, self.tick))
            self.reply(m, Performative.AGREE, content)

    def priority(self, r: Request) -> float:
        hull = self.engine.scenario.hulls[self.engine.ships.hull[r.ship]]
        urgent = 2.0 if r.action.energy < self.behaviour.station.urgent_energy else 0.0
        waited = (self.tick - r.tick) / self.behaviour.station.waiting_scale
        return urgent + r.action.cargo.amount / hull.capacity + waited

    def _assign_terminals(self) -> None:
        for terminal, holder in enumerate(self.harbor.terminals.tolist()):
            if holder >= 0:
                self.assigned.pop(terminal, None)
                continue
            current = self.assigned.get(terminal)
            if current is not None:
                if self.tick <= current.expiry:
                    continue
                self.reply(current.request.message, Performative.FAILURE, Because(Reason.LATE))
                del self.assigned[terminal]
            self.queue = [r for r in self.queue if self.harbor.slot_of(r.ship) is not None]
            if self.queue:
                chosen = max(self.queue, key=self.priority)
                self.queue.remove(chosen)
                self.assigned[terminal] = Assignment(chosen, self.tick + self.behaviour.station.assignment_life)
                self.reply(chosen.message, Performative.INFORM, Terminal(terminal))

    # --- production ----------------------------------------------------------------------------

    def _measure_energy(self) -> None:
        w, n = self.warehouse, self.behaviour.station.need_interval
        gain = 0.05
        self.income += gain * ((w.received - self._received) / n - self.income)
        self.expense += gain * ((w.recharged - self._recharged) / n - self.expense)
        self._received, self._recharged = w.received, w.recharged
        self.crowd += gain * (len(self.queue) - self.crowd)

    def responses(self) -> dict[str, float]:
        """How likely each goal is, before they are compared: a response threshold for each.
        The queue holds back the other ships: one more would only make it longer."""
        b = self.behaviour.station
        ring = self.engine.ring
        stimuli = {"collector": 0.0, **self.stimuli}
        coming = self.work is not None and self.work.hull == "collector"  # it has no slot yet
        if ring is None or len(ring.free()) <= coming:
            return {k: 0.0 for k in stimuli}  # nothing left to build for
        if self.crowd >= b.founding_queue and self._can_found():
            stimuli["founder"] = self.crowd
        stimuli["collector"] = max(b.least_collector_stimulus, 1 - self.income / max(self.expense, 1e-6))
        out = {k: s**2 / (s**2 + b.thresholds[k] ** 2) for k, s in stimuli.items()}
        for kind in self.stimuli:
            out[kind] /= 1 + (self.crowd / b.crowd) ** 2
            if self.income < self.expense:
                out[kind] *= b.energy_short
        return out

    def _can_found(self) -> bool:
        """Whether nobody is founding another station, and there is still time and room for it."""
        b, s, env = self.behaviour.station, self.settings.stations, self.environment
        return (s.founding and len(self.model.stations) < s.most_stations
                and len(self.engine.ring.free()) >= b.founding_slots
                and self.tick - self.last_founding >= b.founding_pause
                and not any(ship < 0 or ship in self.model.ships for ship in env.founders.values())
                and (bool(env.founders) or self.engine.find_place() is not None))

    def _build(self) -> None:
        """One ship at a time: the bay is busy from the first tick of work until the ship leaves.
        In the meantime the station can already save for the next one."""
        b, s = self.behaviour.station, self.settings.stations
        if self.work is not None and self.tick >= self.work.end:
            self._launch()
        if self.tick < b.first_build:
            return
        if self.goal is None:
            response = self.responses()
            total = sum(response.values())
            if total > 0:
                self.goal = str(self.model.rng.choice(list(response), p=np.array(list(response.values())) / total))
                self.goal_since = self.tick
            return
        product, founder = s.costs[self.goal], self.goal == "founder"
        charge = self.engine.scenario.hulls[self.goal].energy_capacity
        if self.goal == "collector":
            charge *= s.collector_charge
        cost = product.energy + charge + (s.founding_energy if founder else 0.0)
        materials = np.array([product.metal, product.silicate])
        ready, first = bool(np.all(self.warehouse.stock >= materials)), b.invest and self.goal == "collector"
        self.warehouse.saved = cost if ready and first else 0.0
        affordable = self.warehouse.energy >= cost + (0.0 if first else b.energy_reserve)
        if ready and affordable and self.work is None and self.harbor.bay == FREE:
            if self.goal == "collector" and not self.arcs.ready():
                return  # the other stations have not agreed yet
            if founder and not self._can_found():
                self.goal = None
                return
            self.work = Work(self.goal, charge, self.tick + s.build_time)
            if founder:
                self.work.site = self._keep_place()
            self.warehouse.saved = 0.0
            self.warehouse.spend(materials, cost)
            if self.goal in self.stimuli:
                self.stimuli[self.goal] *= b.stimulus_drop
            self.goal = None
        elif self.tick - self.goal_since > (b.founding_life if founder else b.goal_life):
            self.goal, self.warehouse.saved = None, 0.0
            if self.work is None:
                self.arcs.withdraw()

    def _launch(self) -> None:
        """The ship is ready: its agent takes over."""
        work = self.work
        ship = self.engine.build(self.body, work.hull, work.charge)
        if ship is None:
            return  # somebody is passing too close to the bay
        self.work = None
        self.model.add_ship(ship)
        self.built[work.hull] += 1
        if work.hull == "collector":
            self.arcs.assign(ship)
        elif work.hull == "founder":
            self.environment.founders[work.site] = ship
            place = Found(self.name, self.engine.bodies.bodies[work.site].name)
            self.send(Performative.INFORM, [self.model.name_of(ship)], place)

    def _keep_place(self) -> int:
        """Choose where the new station will be, and tell the others. If a founder was lost on its
        way, its place is still free."""
        env = self.environment
        site = next(iter(env.founders), -1)
        if site < 0:
            name = f"{STATION_NAME}-{len(self.model.stations) + 1}"
            site = self.engine.add_site(name, self.engine.find_place())
            env.names[name] = site
        env.founders[site] = -1
        self.last_founding = self.tick
        others = [name for name in self.model.stations if name != self.name]
        if others:
            self.send(Performative.INFORM, others, Found(self.name, self.engine.bodies.bodies[site].name))
        return site

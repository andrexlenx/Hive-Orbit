"""MegaStation: it manages what it owns, that is terminals, warehouse and bay. It gives no orders
to the ships and does not know where they are. With the other stations it agrees on the arcs of
the Dyson ring."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from .acl import Message, Performative, Protocol
from .agent import FipaAgent
from .arcs import Arcs
from .ontology import Because, Content, Dock, Need, Reason, Terminal
from .rules import MATERIALS

if TYPE_CHECKING:
    from .model import HiveOrbit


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


class Station(FipaAgent):
    def __init__(self, model: HiveOrbit, body: int) -> None:
        super().__init__(model, model.engine.scenario.bodies[body].name)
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
        self.last_build = -self.rules.build_interval
        self.crowd = 0.0  # ships in the queue, smoothed
        self.income, self.expense = 0.0, 0.0  # energy per tick, smoothed
        self._received, self._recharged = 0.0, 0.0  # at the last measure

    @property
    def harbor(self):
        return self.engine.harbors[self.body]

    def need(self) -> Need:
        stock = self.warehouse.stock
        target = np.array([self.rules.stock_target[m] for m in MATERIALS])
        return Need(self.name, *np.clip(1 - stock / target, 0, 1).tolist(), len(self.queue), self.tick)

    def perceive(self) -> None:
        super().perceive()
        for e in self.events:
            if e.kind == "docking":
                self._look_at_cargo(e.ship)
        self.events = []

    def _look_at_cargo(self, ship: int) -> None:
        """What arrives tells what is missing: haulers with an empty hold that ore is scarce,
        miners with a full one that nobody collects it."""
        hull = self.engine.ships.hull[ship]
        load = self.engine.cargo(ship) / self.engine.scenario.hulls[hull].capacity
        kind, seen = ("miner", 1 - load) if hull == "hauler" else ("hauler", load)
        self.stimuli[kind] += self.rules.stimulus_gain * (seen - self.stimuli[kind])

    def act(self) -> None:
        for m, content in self.mail:
            self._answer(m, content)
        self._assign_terminals()
        self.waited += len(self.queue)
        self.arcs.step()
        if self.tick % self.rules.need_interval == 0:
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
        urgent = 2.0 if r.action.energy < self.rules.urgent_energy else 0.0
        return urgent + r.action.cargo.amount / hull.capacity + (self.tick - r.tick) / self.rules.waiting_scale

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
                self.assigned[terminal] = Assignment(chosen, self.tick + self.rules.assignment_life)
                self.reply(chosen.message, Performative.INFORM, Terminal(terminal))

    # --- production ----------------------------------------------------------------------------

    def _measure_energy(self) -> None:
        w, n = self.warehouse, self.rules.need_interval
        gain = 0.05
        self.income += gain * ((w.received - self._received) / n - self.income)
        self.expense += gain * ((w.recharged - self._recharged) / n - self.expense)
        self._received, self._recharged = w.received, w.recharged
        self.crowd += gain * (len(self.queue) - self.crowd)

    def responses(self) -> dict[str, float]:
        """How likely each goal is, before they are compared: a response threshold for each.
        The queue holds back the other ships: one more would only make it longer."""
        r = self.rules
        ring = self.engine.ring
        stimuli = {"collector": 0.0, **self.stimuli}
        if ring is None or not ring.free():
            return {k: 0.0 for k in stimuli}  # nothing left to build for
        stimuli["collector"] = max(r.least_collector_stimulus, 1 - self.income / max(self.expense, 1e-6))
        out = {k: s**2 / (s**2 + r.thresholds[k] ** 2) for k, s in stimuli.items()}
        for kind in self.stimuli:
            out[kind] /= 1 + (self.crowd / r.crowd) ** 2
            if self.income < self.expense:
                out[kind] *= r.energy_short
        return out

    def _build(self) -> None:
        r = self.rules
        if self.tick < r.first_build:
            return
        if self.goal is None:
            response = self.responses()
            total = sum(response.values())
            if total > 0:
                self.goal = str(self.model.rng.choice(list(response), p=np.array(list(response.values())) / total))
                self.goal_since = self.tick
            return
        product = r.products[self.goal]
        battery = self.engine.scenario.hulls[self.goal].energy_capacity
        charge = battery * (r.collector_charge if self.goal == "collector" else 1.0)
        materials = np.array([product.metal, product.silicate])
        ready, first = bool(np.all(self.warehouse.stock >= materials)), r.invest and self.goal == "collector"
        self.warehouse.saved = product.energy + charge if ready and first else 0.0
        affordable = self.warehouse.energy >= product.energy + charge + (0.0 if first else r.energy_reserve)
        if ready and affordable and self.tick - self.last_build >= r.build_interval:
            if self.goal == "collector" and not self.arcs.ready():
                return  # the other stations have not agreed yet
            ship = self.engine.build(self.body, self.goal, charge)
            if ship is None:
                return  # the bay is not empty yet
            self.warehouse.saved = 0.0
            self.warehouse.spend(materials, product.energy + charge)
            self.model.add_ship(ship)
            self.last_build = self.tick
            self.built[self.goal] += 1
            if self.goal == "collector":
                self.arcs.assign(ship)
            if self.goal in self.stimuli:
                self.stimuli[self.goal] *= r.stimulus_drop
            self.goal = None
        elif self.tick - self.goal_since > r.goal_life:
            self.goal, self.warehouse.saved = None, 0.0
            self.arcs.withdraw()

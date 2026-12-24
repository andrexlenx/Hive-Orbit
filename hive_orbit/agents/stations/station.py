"""MegaStation: it manages what it owns, that is terminals, warehouse and bays. It gives no orders
to the ships and does not know where they are.

The station is the agent: it has the name, the mail and the warehouse. What it decides is in its
parts: `Terminals`, `Production`, `Upgrading`, `Founding` and, with the other stations, `Arcs`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from hive_orbit.agents.agent import FipaAgent
from hive_orbit.agents.messages.acl import Message, Performative, Protocol
from hive_orbit.agents.messages.ontology import Content, Dock, Found, Need
from hive_orbit.settings.asteroids import MATERIALS

from .arcs import Arcs
from .founding import Founding
from .production import Production
from .terminals import Terminals
from .upgrading import Upgrading

if TYPE_CHECKING:
    from hive_orbit.simulation.model import HiveOrbit


class Station(FipaAgent):
    def __init__(self, model: HiveOrbit, body: int) -> None:
        super().__init__(model, model.engine.bodies.bodies[body].name)
        self.body = body
        self.warehouse = self.environment.warehouses[body]
        self.terminals = Terminals(self)
        self.arcs = Arcs(self)
        self.founding = Founding(self)
        self.upgrading = Upgrading(self)
        self.production = Production(self)

    @property
    def harbor(self):
        return self.engine.harbors[self.body]

    def need(self) -> Need:
        stock = self.warehouse.stock
        target = np.array([self.behaviour.station.stock_target[m] for m in MATERIALS])
        return Need(self.name, *np.clip(1 - stock / target, 0, 1).tolist(), len(self.terminals.queue),
                    len(self.harbor.terminals), self.tick)

    def perceive(self) -> None:
        super().perceive()
        for e in self.events:
            if e.kind == "docking":
                self.production.look_at_cargo(e.ship)
        self.events = []

    def hear(self, content: Content) -> None:
        """Another station is founding one: that is enough for now."""
        if isinstance(content, Found):
            self.founding.last = self.tick
            if self.production.goal == "founder":
                self.production.goal = None

    def act(self) -> None:
        for m, content in self.mail:
            self._answer(m, content)
        self.terminals.step()
        self.arcs.step()
        if self.tick % self.behaviour.station.need_interval == 0:
            self.production.measure_energy()
            self.terminals.measure_queue()
            self.upgrading.measure_ore(self.behaviour.station.need_interval)
            listeners = self.model.near_station(self)
            if listeners:
                self.send(Performative.INFORM, listeners, self.need())
        self.production.step()
        self.upgrading.step()

    def _answer(self, m: Message, content: Content) -> None:
        if m.performative == Performative.NOT_UNDERSTOOD:
            return
        if m.protocol == Protocol.PROPOSE:
            self.arcs.handle(m, content)
        elif m.protocol == Protocol.REQUEST and isinstance(content, Dock):
            self.terminals.handle(m, content)
        else:
            self.not_understood(m)

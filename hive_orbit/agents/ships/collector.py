"""Collector: it chooses a slot of the Dyson ring, flies there, opens and never moves again.
With more than one station, it chooses in the arc that they have agreed on.

It builds as wasps do: what is already there shows where to add the next piece.
"""

from __future__ import annotations

import numpy as np

from hive_orbit.agents.messages.ontology import Content, FillArc

from .ship import ShipAgent, State


class Collector(ShipAgent):
    arc: FillArc | None = None  # None for the whole ring

    def perceive(self) -> None:
        if self.state != State.INSTALLED:
            super().perceive()

    def act(self) -> None:
        if self.state != State.INSTALLED:
            super().act()

    def notice(self, kind: str, data: dict) -> None:
        super().notice(kind, data)
        if kind == "installed":
            self.enter(State.INSTALLED)

    def hear(self, content: Content) -> None:
        if isinstance(content, FillArc):
            self.arc = content

    def recovered(self) -> None:
        self.arc = None  # in the meantime the stations have used it for another one
        self.enter(State.IDLE)

    def work(self) -> None:
        if self.state == State.IDLE and self.tick >= self.ready and not self._choose_slot():
            self.later()

    def _choose_slot(self) -> bool:
        e, b = self.engine, self.behaviour
        free = e.ring.free()
        if self.arc is not None:
            free = [slot for slot in self.arc.covers(len(e.ring.slots)) if slot in free] or free
        if not free:
            return False
        neighbors = e.ring.neighbors(e.ring.slots >= 0)
        weight = 1 + b.collector.compactness * neighbors[free]
        drawn = self.model.rng.choice(free, min(b.collector.slots_compared, len(free)), replace=False,
                                      p=weight / weight.sum())
        trips = [(t, slot) for slot in drawn.tolist()
                 if (t := e.estimate_slot(self.ship, slot, b.collector.pace)) is not None
                 and t.energy * b.trips.margin <= self.energy]
        if not trips:
            return False
        trip, _ = max(trips, key=lambda x: (1 + neighbors[x[1]]) / x[0].energy)
        if e.start(trip) is None:
            return False
        self.enter(State.TO_RING)
        return True

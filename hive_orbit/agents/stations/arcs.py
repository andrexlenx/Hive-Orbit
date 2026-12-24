"""How the stations share the Dyson ring, with the FIPA Propose protocol.

Before it builds a collector, a station proposes to the others the arc that it wants to fill.
The collector then chooses its slot in there. An arc is for one collector: once that has left,
its slot is held and the rest of the arc is open again. No station decides for the others.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from hive_orbit.agents.messages.acl import Message, Performative, Protocol
from hive_orbit.agents.messages.ontology import Because, Content, FillArc, Reason

if TYPE_CHECKING:
    from .station import Station


class Arcs:
    """The arcs as one station knows them: its own and those that it has granted."""

    def __init__(self, station: Station) -> None:
        self.station = station
        self.built = 0  # collectors, so far
        self.arc: FillArc | None = None  # its own, proposed or agreed
        self.ship = -1  # the collector built for it, until it leaves
        self.conversation = ""
        self.deadline = 0  # for the answers: silence means consent
        self.silent: set[str] = set()  # who has not answered yet
        self.granted: dict[str, tuple[str, FillArc]] = {}  # by station, with the conversation

    @property
    def others(self) -> list[str]:
        return [name for name in self.station.model.stations if name != self.station.name]

    @property
    def agreed(self) -> bool:
        return self.arc is not None and (not self.silent or self.station.tick > self.deadline)

    def ready(self) -> bool:
        """Whether a collector can be built now. If there is no arc for it, propose one."""
        if not self.others:
            return True  # the whole ring is for this station
        if self.ship >= 0:
            return False
        if self.arc is None:
            self._propose()
        return self.agreed

    def assign(self, ship: int) -> None:
        """A collector has been built: tell it where to go."""
        self.built += 1
        if self.arc is not None:
            self.ship = ship
            self.station.send(Performative.INFORM, [self.station.model.name_of(ship)], self.arc)
            self._count("agreed")

    def step(self) -> None:
        if self.ship >= 0 and self.ship not in self.station.harbor.bays:
            self._close(Performative.INFORM)  # it has left, and it holds its slot

    def withdraw(self) -> None:
        if self.arc is not None and self.ship < 0:
            self._close(Performative.CANCEL)

    def handle(self, m: Message, content: Content) -> None:
        ours = self.arc is not None and m.conversation_id == self.conversation
        match m.performative:
            case Performative.PROPOSE if isinstance(content, FillArc):
                self._consider(m, content)
            case Performative.ACCEPT_PROPOSAL if ours:
                self.silent.discard(m.sender)
            case Performative.REJECT_PROPOSAL if ours:
                self._count("refused")
                self.withdraw()
            case Performative.INFORM | Performative.CANCEL:
                if m.sender in self.granted and self.granted[m.sender][0] == m.conversation_id:
                    del self.granted[m.sender]
            case Performative.ACCEPT_PROPOSAL | Performative.REJECT_PROPOSAL | Performative.NOT_UNDERSTOOD:
                pass  # about an arc that no longer matters
            case _:
                self.station.not_understood(m)

    def _consider(self, m: Message, theirs: FillArc) -> None:
        """Two stations that propose the same slots in the same tick both apply the same rule,
        so they agree without a third one: fewer collectors first, then the name."""
        if self.arc is not None and self._slots(self.arc) & self._slots(theirs):
            if self.agreed or (self.arc.built, self.station.name) < (theirs.built, m.sender):
                self.station.reply(m, Performative.REJECT_PROPOSAL, Because(Reason.TAKEN))
                return
            self._count("refused")
            self.withdraw()
        self.granted[m.sender] = m.conversation_id, theirs
        self.station.reply(m, Performative.ACCEPT_PROPOSAL, theirs)

    def _propose(self) -> None:
        s = self.station
        arc = self._choose()
        if arc is None:
            return  # every free slot is already promised
        self.arc, self.silent, self.deadline = arc, set(self.others), s.tick + s.behaviour.arcs.deadline
        self.conversation = s.send(Performative.PROPOSE, self.others, arc, Protocol.PROPOSE,
                                   reply_by=self.deadline).conversation_id

    def _choose(self) -> FillArc | None:
        """Around a free slot, better if beside other collectors, without the slots granted."""
        ring, b, rng = self.station.engine.ring, self.station.behaviour, self.station.model.rng
        granted = set().union(*(self._slots(arc) for _, arc in self.granted.values()))
        free = [slot for slot in ring.free() if slot not in granted]
        if not free:
            return None
        weight = 1 + b.collector.compactness * ring.neighbors(ring.slots >= 0)[free]
        first = last = int(rng.choice(free, p=weight / weight.sum()))
        n, grown = len(ring.slots), True
        while grown:
            grown = False
            for side in (-1, 1):
                end = first - 1 if side < 0 else last + 1
                if last - first + 1 < min(b.arcs.slots, n) and end % n not in granted:
                    first, last, grown = min(first, end), max(last, end), True
        return FillArc(self.station.name, first % n, last - first + 1, self.built)

    def _slots(self, arc: FillArc) -> set[int]:
        return set(arc.covers(len(self.station.engine.ring.slots)))

    def _close(self, outcome: Performative) -> None:
        self.station.send(outcome, self.others, self.arc, Protocol.PROPOSE, conversation=self.conversation)
        self.arc, self.ship = None, -1

    def _count(self, outcome: str) -> None:
        self.station.model.calls[f"arc {outcome}"] += 1

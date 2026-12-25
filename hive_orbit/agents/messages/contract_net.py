"""The side of the FIPA Contract Net that calls and chooses. The other side is in `hauler.py`."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .acl import Message, Performative, Protocol
from .ontology import Because, Offer, PickUp, Reason, Rescue

if TYPE_CHECKING:
    from hive_orbit.agents.agent import FipaAgent


class Initiator:
    """One call at a time: it waits for proposals until a deadline, accepts the best one and
    then waits for the work to be done, but not forever."""

    def __init__(self, agent: FipaAgent, name: str, *cost: str) -> None:
        self.agent = agent
        self.name = name  # in the metrics
        self.cost = cost  # what to compare in the offers, the first one first: the lowest wins
        self.action: PickUp | Rescue | None = None
        self.conversation = ""
        self.deadline = 0  # for the proposals, then for the contract
        self.proposals: list[tuple[Message, Offer]] = []
        self.contract: Message | None = None  # the proposal accepted

    @property
    def busy(self) -> bool:
        return self.action is not None

    def call(self, action: PickUp | Rescue, receivers: list[str]) -> bool:
        if self.busy:
            return False
        if not receivers:
            self._count("unheard")
            return False
        a = self.agent
        self._count("made")
        self.action, self.proposals, self.contract = action, [], None
        self.deadline = a.tick + a.behaviour.contracts.call_deadline
        self.conversation = a.send(Performative.CFP, receivers, action, Protocol.CONTRACT_NET,
                                   reply_by=self.deadline).conversation_id
        return True

    def handle(self, m: Message, content: Any) -> bool:
        """React to an answer. True if the work has been done."""
        ours = self.busy and m.conversation_id == self.conversation
        chosen = ours and self.contract is not None and m.sender == self.contract.sender
        match m.performative:
            case Performative.PROPOSE if ours and self.contract is None and isinstance(content, Offer):
                self.proposals.append((m, content))
            case Performative.PROPOSE:
                self.agent.reply(m, Performative.REJECT_PROPOSAL, Because(Reason.LATE))
            case Performative.INFORM if chosen and isinstance(content, Offer):
                self._count("served")
                self.close()
                return True
            case Performative.FAILURE | Performative.NOT_UNDERSTOOD if chosen:
                self.close()
        return False

    def step(self) -> None:
        a = self.agent
        if not self.busy or a.tick <= self.deadline:
            return
        if self.contract is not None:
            a.reply(self.contract, Performative.CANCEL, self.action)
            self._count("lapsed")
            self.close()
        elif not self.proposals:
            self._count("unanswered")
            self.close()
        else:
            best, offer = min(self.proposals, key=lambda p: [getattr(p[1], name) for name in self.cost])
            for m, _ in self.proposals:
                if m is not best:
                    a.reply(m, Performative.REJECT_PROPOSAL, Because(Reason.OUTBID))
            a.reply(best, Performative.ACCEPT_PROPOSAL, offer)
            self.contract = best
            self.deadline = a.tick + a.behaviour.contracts.life(offer.arrival - a.tick)

    def cancel(self) -> None:
        """The work is no longer needed."""
        if self.contract is not None:
            self.agent.reply(self.contract, Performative.CANCEL, self.action)
        self.close()

    def _count(self, outcome: str) -> None:
        self.agent.model.calls[f"{self.name} {outcome}"] += 1

    def close(self) -> None:
        self.action = self.contract = None
        self.proposals = []

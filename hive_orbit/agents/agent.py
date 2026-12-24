"""What all agents have in common: a name, a mailbox and the rules of the conversation."""

from __future__ import annotations

from typing import TYPE_CHECKING

import mesa

from hive_orbit.agents.messages.acl import Message, Performative, Protocol
from hive_orbit.agents.messages.ontology import Because, Content, InvalidContent, Reason, decode
from hive_orbit.physics import Event

if TYPE_CHECKING:
    from hive_orbit.simulation.model import HiveOrbit


class FipaAgent(mesa.Agent):
    """At each tick all agents `perceive` the same instant, then `act` one at a time."""

    model: HiveOrbit

    def __init__(self, model: HiveOrbit, name: str) -> None:
        super().__init__(model)
        self.name = name
        self.engine, self.environment = model.engine, model.environment
        self.settings, self.behaviour = model.settings, model.settings.behaviour
        self.mail: list[tuple[Message, Content]] = []  # to be handled in `act`
        self.events: list[Event] = []  # of the last tick, from the engine
        self._count = 0

    @property
    def tick(self) -> int:
        return self.engine.tick

    # --- messages --------------------------------------------------------------------------

    def send(
        self, performative: Performative, receivers: list[str], content: Content, protocol: Protocol | None = None,
        *, reply_by: int | None = None, answering: Message | None = None, conversation: str | None = None,
    ) -> Message:
        self._count += 1
        own = f"{self.name}:{self._count}"
        m = Message(
            performative, self.name, tuple(receivers), content.encode(), protocol=protocol,
            conversation_id=answering.conversation_id if answering else conversation or own, reply_with=own,
            in_reply_to=answering.reply_with if answering else None, reply_by=reply_by,
        )
        self.model.network.send(m)
        return m

    def reply(
        self, m: Message, performative: Performative, content: Content, reply_by: int | None = None
    ) -> Message:
        return self.send(performative, [m.sender], content, m.protocol, reply_by=reply_by, answering=m)

    def perceive(self) -> None:
        self.mail = []
        for m in self.model.network.inboxes.get(self.name, []):
            try:
                content = decode(m.content)
            except InvalidContent:
                self.not_understood(m)
                continue
            if m.protocol is None:
                self.hear(content)
            else:
                self.mail.append((m, content))

    def not_understood(self, m: Message) -> None:
        if m.performative != Performative.NOT_UNDERSTOOD:  # or two agents could go on forever
            self.reply(m, Performative.NOT_UNDERSTOOD, Because(Reason.NOT_UNDERSTOOD))

    def hear(self, content: Content) -> None:
        """An announcement."""

    def act(self) -> None:
        raise NotImplementedError

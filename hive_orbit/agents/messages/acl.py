"""FIPA-ACL messages (SC00061G), with the communicative acts that the agents use (SC00037J)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class Performative(StrEnum):
    CFP = "cfp"
    PROPOSE = "propose"
    REFUSE = "refuse"
    ACCEPT_PROPOSAL = "accept-proposal"
    REJECT_PROPOSAL = "reject-proposal"
    REQUEST = "request"
    AGREE = "agree"
    INFORM = "inform"
    FAILURE = "failure"
    CANCEL = "cancel"
    NOT_UNDERSTOOD = "not-understood"


class Protocol(StrEnum):
    CONTRACT_NET = "fipa-contract-net"  # SC00029H
    REQUEST = "fipa-request"  # SC00026H
    PROPOSE = "fipa-propose"  # SC00036H


@dataclass(frozen=True)
class Message:
    """The standard only requires the performative; here sender, receivers, content, ontology
    and conversation are always there. Times are ticks."""

    performative: Performative
    sender: str
    receivers: tuple[str, ...]
    content: dict[str, Any]
    conversation_id: str
    reply_with: str
    protocol: Protocol | None = None  # None for an announcement
    in_reply_to: str | None = None
    reply_by: int | None = None
    reply_to: str | None = None
    language: str = "json"
    encoding: str = "utf-8"
    ontology: str = "hive-orbit"

    def to_dict(self) -> dict[str, Any]:
        """The message with the names of the standard, without the parameters it does not use."""
        d = {
            "performative": self.performative.value,
            "sender": self.sender,
            "receiver": list(self.receivers),
            "reply-to": self.reply_to,
            "content": self.content,
            "language": self.language,
            "encoding": self.encoding,
            "ontology": self.ontology,
            "protocol": self.protocol and self.protocol.value,
            "conversation-id": self.conversation_id,
            "reply-with": self.reply_with,
            "in-reply-to": self.in_reply_to,
            "reply-by": self.reply_by,
        }
        return {k: v for k, v in d.items() if v is not None}

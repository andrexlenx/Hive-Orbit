"""The short-range radio: it carries the messages from one tick to the next."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable

import numpy as np

from physics.orbits import Vectors

from .acl import Message


class Network:
    def __init__(self, radius: float, position: Callable[[str], Vectors | None]) -> None:
        self.radius = radius
        self.position = position  # of an agent, None if it no longer exists
        self.outbox: list[Message] = []
        self.inboxes: dict[str, list[Message]] = defaultdict(list)
        self.sent: Counter[str] = Counter()  # by performative
        self.lost = 0  # deliveries that failed because the receiver had gone out of range

    def send(self, message: Message) -> None:
        self.outbox.append(message)
        self.sent[message.performative] += 1

    def deliver(self) -> list[Message]:
        """What was sent in the last tick reaches those who are still in range. The sender is
        not told about the others."""
        delivered, self.outbox = self.outbox, []
        self.inboxes.clear()
        for m in delivered:
            here = self.position(m.sender)
            for name in m.receivers:
                there = self.position(name)
                if here is None or there is None or np.linalg.norm(here - there) > self.radius:
                    self.lost += 1
                else:
                    self.inboxes[name].append(m)
        return delivered

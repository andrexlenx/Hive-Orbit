"""Who docks next: the ships ask with a FIPA Request, and the station chooses."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from hive_orbit.agents.messages.acl import Message, Performative
from hive_orbit.agents.messages.ontology import Because, Dock, Reason, Terminal

if TYPE_CHECKING:
    from .station import Station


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


class Terminals:
    def __init__(self, station: Station) -> None:
        self.station = station
        self.queue: list[Request] = []
        self.assigned: dict[int, Assignment] = {}  # by terminal
        self.waited = 0  # length of the queue, added up tick after tick
        self.crowd = 0.0  # ships in the queue, smoothed
        self.load = 0.0  # ships at the terminals or waiting for one, for each terminal, smoothed

    def handle(self, m: Message, action: Dock) -> None:
        s = self.station
        if m.performative == Performative.CANCEL:
            self.queue = [r for r in self.queue if r.message.conversation_id != m.conversation_id]
        elif m.performative != Performative.REQUEST:
            s.not_understood(m)
        elif action.station != s.name or s.harbor.slot_of(s.model.ship_of(m.sender)) is None:
            s.reply(m, Performative.REFUSE, Because(Reason.NO_ROUTE))
        else:
            self.queue = [r for r in self.queue if r.message.sender != m.sender]
            self.queue.append(Request(m, s.model.ship_of(m.sender), action, s.tick))
            s.reply(m, Performative.AGREE, action)

    def priority(self, r: Request) -> float:
        s, b = self.station, self.station.behaviour.station
        hull = s.engine.scenario.hulls[s.engine.ships.hull[r.ship]]
        urgent = 2.0 if r.action.energy < b.urgent_energy else 0.0
        return urgent + r.action.cargo.amount / hull.capacity + (s.tick - r.tick) / b.waiting_scale

    def step(self) -> None:
        """Assign the free terminals, unless the station is closed."""
        s = self.station
        for terminal, holder in enumerate(s.harbor.terminals.tolist()):
            if holder >= 0:
                self.assigned.pop(terminal, None)
                continue
            current = self.assigned.get(terminal)
            if current is not None:
                if s.tick <= current.expiry:
                    continue
                s.reply(current.request.message, Performative.FAILURE, Because(Reason.LATE))
                del self.assigned[terminal]
            self.queue = [r for r in self.queue if s.harbor.slot_of(r.ship) is not None]
            if self.queue and not s.upgrading.closed:
                chosen = max(self.queue, key=self.priority)
                self.queue.remove(chosen)
                self.assigned[terminal] = Assignment(chosen, s.tick + s.behaviour.station.assignment_life)
                s.reply(chosen.message, Performative.INFORM, Terminal(terminal))
        self.waited += len(self.queue)

    def measure_queue(self) -> None:
        gain = 0.05
        holders = self.station.harbor.terminals.tolist()
        busy = {terminal for terminal, ship in enumerate(holders) if ship >= 0} | set(self.assigned)
        self.crowd += gain * (len(self.queue) - self.crowd)
        self.load += gain * ((len(busy) + len(self.queue)) / len(holders) - self.load)

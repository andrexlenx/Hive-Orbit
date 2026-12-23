"""Hauler: it waits where it expects cargo, answers the calls of the miners and helps the ships
without energy. On its way it brings the news of the station to the belt."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from .acl import Message, Performative, Protocol
from .ontology import Because, Content, Offer, PickUp, Reason, Rescue
from .ship import ShipAgent, State

if TYPE_CHECKING:
    from .model import HiveOrbit

USUAL_COST = 1.1  # energy for a unit of cargo, before the hauler has its own figures


@dataclass
class Job:
    """What the hauler has offered to do and, once accepted, must do."""

    call: Message
    action: PickUp | Rescue
    other: int  # ship to reach
    offer: Offer
    expiry: int  # of the offer
    accepted: bool = False


class Hauler(ShipAgent):
    def __init__(self, model: HiveOrbit, ship: int) -> None:
        super().__init__(model, ship)
        self.job: Job | None = None
        self.spent, self.carried = 0.0, 0.0  # energy and cargo of the last journeys
        self.way_home = 0.0  # energy to go home from the last asteroid with a full hold

    @property
    def reserve(self) -> float:
        """Energy that it never promises to others."""
        return max(self.rules.hauler_reserve * self.battery, self.rules.margin * self.way_home)

    # --- where to wait -----------------------------------------------------------------------

    def choose_zone(self) -> bool:
        """Where cargo has been heard of or, without news, near and rich asteroids."""
        r, e = self.rules, self.environment
        near = 1 / (1 + self.distances() / r.near)
        weight = np.zeros(len(e.asteroids))
        for k, a in enumerate(e.asteroids.tolist()):
            amount, tick = self.waiting.get(a, (0.0, 0))
            if amount > 0 and a != self.body and self.tick - tick < r.waiting_expiry:
                weight[k] = (amount + r.smallest_pickup) * np.exp(-(self.tick - tick) / r.waiting_lifetime) * near[k]
        if not weight.any():
            grades = np.array([e.spectral_class(a).expected_grade for a in e.asteroids.tolist()])
            weight = grades * near**2 * (e.asteroids != self.body)
        n = min(r.candidates, np.count_nonzero(weight))
        for a in self.model.rng.choice(e.asteroids, n, replace=False, p=weight / weight.sum()).tolist():
            trip = self.affordable(lambda pace, a=a: self.engine.estimate_trip(self.ship, a, pace),
                                   self.reserve, r.paces)
            if self.engine.start(trip) is not None:
                self.enter(State.PATROLLING)
                return True
        return False

    def arrived(self) -> None:
        self.enter(State.LISTENING)
        self._measure_way_home()
        listeners = self.in_range("miner", "hauler")
        if listeners and self.need.tick >= 0:
            self.send(Performative.INFORM, listeners, self.need)

    def _measure_way_home(self) -> None:
        hull = self.engine.scenario.hulls[self.hull]
        trip = self.engine.estimate_trip(self.ship, self.model.station.body, self.rules.home_paces[1],
                                         mass=hull.empty_mass + hull.capacity)
        if trip is not None:
            self.way_home = trip.energy

    def work(self) -> None:
        r = self.rules
        if self.job is not None and not self.job.accepted and self.tick > self.job.expiry:
            self.job = None
        if self.state == State.LOADING:
            if self.tick - self.since >= r.loading:
                self._load()
        elif self.state == State.DOCKED:
            if not self.choose_zone():
                self.later()
        elif self.state == State.LISTENING and self.job is None:
            if (self.tick + self.ship) % r.beacon_interval == 0:
                self._measure_way_home()
            waited = self.tick - self.since
            if (self.load >= r.full_enough * self.capacity or self.energy < self.reserve
                    or (waited > r.patience and self.load > r.patient_load * self.capacity)):
                self.go_home()
            elif waited > r.patience and self.tick >= self.ready:
                self._move_on()
        elif self.state == State.IDLE and self.tick >= self.ready:
            self._move_on()

    def _move_on(self) -> None:
        if self.energy < self.reserve + self.rules.home_margin:
            self.go_home()
        elif not self.choose_zone():
            self.later()

    # --- offers --------------------------------------------------------------------------------

    def _consider(self, m: Message, action: PickUp | Rescue) -> None:
        """Answer a call: an offer, or the reason why not."""
        transport = isinstance(action, PickUp)
        if transport:
            asteroid = self.environment.names[action.asteroid]
            self.expect_cargo(asteroid, action.cargo.amount, self.tick)
        willing = (State.PATROLLING, State.LISTENING) if transport else (
            State.PATROLLING, State.LISTENING, State.HOMEWARD)
        if self.job is not None or self.state not in willing:
            answer: Offer | Reason = Reason.BUSY
        else:
            other = self.model.ship_of(m.sender)
            answer = self._offer_transport(action, other) if transport else self._offer_rescue(action, other)
        if isinstance(answer, Reason):
            self.reply(m, Performative.REFUSE, Because(answer))
            return
        self.job = Job(m, action, other, answer, self.tick + self.rules.proposal_life)
        self.reply(m, Performative.PROPOSE, answer, reply_by=self.job.expiry)

    def _offer_transport(self, action: PickUp, miner: int) -> Offer | Reason:
        room = self.capacity - self.load
        if room < self.rules.smallest_pickup:
            return Reason.NO_HOLD
        duration, cost = 0, 0.0
        if not self._beside(miner):
            for pace in self.rules.paces[:2]:
                trip = self.engine.estimate_meeting(self.ship, miner, pace)
                if trip is None:
                    return Reason.NO_ROUTE
                duration, cost = trip.duration, trip.energy * self.rules.margin
                if cost + self.reserve <= self.energy:
                    break
        spare = self.energy - cost - self.reserve
        if spare < 0:
            return Reason.LOW_ENERGY
        cargo = min(room, action.cargo.amount + action.rate * duration)
        return Offer(self.tick + duration, cargo, min(action.energy / self._efficiency, spare))

    def _offer_rescue(self, action: Rescue, other: int) -> Offer | Reason:
        """Worth it when the cargo recovered and the value of the ship pay for the detour and
        for the energy given, part of which is lost."""
        e, r, s = self.engine, self.rules, self.engine.ships
        cargo = min(self.capacity - self.load, action.cargo.amount)
        home, pace = self.model.station.body, r.home_paces[1]
        trip = e.estimate_meeting(self.ship, other, r.rescue_pace)
        light = trip and e.estimate_trip(other, home, pace, mass=s.mass[other] - cargo)
        back = light and e.estimate_trip(other, home, pace, mass=s.mass[self.ship] + cargo)
        if trip is None or light is None or back is None:
            return Reason.NO_ROUTE
        missing = r.home_margin * light.energy + r.home_spare - action.energy
        given = max(missing, r.home_spare) / self._efficiency
        detour = trip.energy + back.energy
        if self.energy < given + r.home_margin * detour:
            return Reason.LOW_ENERGY  # it would need help as well
        usual_cost = self.spent / self.carried if self.carried > 1 else USUAL_COST
        if cargo * usual_cost + e.scenario.parameters.ship_value < detour + given:
            return Reason.NOT_WORTH_IT
        return Offer(trip.arrival, cargo, given)

    @property
    def _efficiency(self) -> float:
        return self.engine.scenario.parameters.transfer_efficiency

    def _beside(self, other: int) -> bool:
        s = self.engine.ships
        return s.partner[self.ship] == other and self.ship not in self.engine.trips

    # --- contracts -----------------------------------------------------------------------------

    def _start(self, job: Job) -> None:
        job.accepted = True
        rescue = isinstance(job.action, Rescue)
        if self._beside(job.other):
            self.enter(State.LOADING)
            return
        for pace in (self.rules.rescue_pace,) if rescue else self.rules.paces[:2]:
            trip = self.engine.estimate_meeting(self.ship, job.other, pace)
            if trip is None:
                break
            if trip.energy * self.rules.margin + job.offer.energy <= self.energy and self.engine.start(trip):
                self.enter(State.TO_RESCUE if rescue else State.TO_MINER)
                return
        self._fail(Reason.NO_ROUTE)

    def _load(self) -> None:
        """Take the cargo and leave some energy."""
        job, transport = self.job, isinstance(self.job.action, PickUp)
        cargo = min(self.capacity - self.load, self.engine.cargo(job.other))
        energy = min(job.offer.energy, max(self.energy - self.reserve, 0.0) if transport else self.energy)
        self.enter(State.LISTENING if transport else State.LEAVING)
        if not self.environment.exchange(self.ship, job.other, energy, cargo if transport else job.offer.cargo):
            self._fail(Reason.GONE)
            return
        self.job = None
        self.reply(job.call, Performative.INFORM, Offer(self.tick, cargo, energy))

    def _fail(self, reason: Reason) -> None:
        job, self.job = self.job, None
        if job is not None and job.accepted:
            self.reply(job.call, Performative.FAILURE, Because(reason))

    def stop(self) -> None:
        self._fail(Reason.LOW_ENERGY)

    # --- what happens --------------------------------------------------------------------------

    def notice(self, kind: str, data: dict) -> None:
        if kind == "docking" and self.load > 0:
            self.spent = 0.8 * self.spent + self.battery - self.energy
            self.carried = 0.8 * self.carried + self.load
        super().notice(kind, data)
        if kind == "meeting":
            self.enter(State.LISTENING if self.job is None else State.LOADING)
            if self.job is not None and isinstance(self.job.action, Rescue):
                self._load()
        elif kind == "partner_left" and self.job is not None:
            self._fail(Reason.GONE)
            self.enter(State.PATROLLING)  # it still arrives at the asteroid

    def handle(self, m: Message, content: Content) -> bool:
        if m.protocol != Protocol.CONTRACT_NET or m.conversation_id == self.rescue.conversation:
            return super().handle(m, content)
        ours = self.job is not None and m.conversation_id == self.job.call.conversation_id
        match m.performative:
            case Performative.CFP if isinstance(content, (PickUp, Rescue)):
                self._consider(m, content)
            case Performative.ACCEPT_PROPOSAL if ours and not self.job.accepted:
                self._start(self.job)
            case Performative.ACCEPT_PROPOSAL:
                self.reply(m, Performative.FAILURE, Because(Reason.LATE))
            case Performative.REJECT_PROPOSAL if ours:
                self.job = None
            case Performative.CANCEL:
                if ours:
                    self.job = None
                    if self.state in (State.TO_MINER, State.TO_RESCUE):
                        self.enter(State.PATROLLING)
                    elif self.state == State.LOADING:
                        self.enter(State.LISTENING)
                self.reply(m, Performative.INFORM, Offer(self.tick, 0.0, 0.0))
            case Performative.REJECT_PROPOSAL | Performative.NOT_UNDERSTOOD:
                pass
            case _:
                return False
        return True

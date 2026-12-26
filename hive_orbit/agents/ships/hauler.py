"""Hauler: it waits where it expects cargo and no other hauler, answers the calls of the miners and
helps the ships without energy. On its way it brings the news of the stations to the belt."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

from hive_orbit.agents.messages.acl import Message, Performative, Protocol
from hive_orbit.agents.messages.ontology import Because, Content, Offer, PickUp, Reason, Rescue

from .ship import ShipAgent, State

if TYPE_CHECKING:
    from hive_orbit.simulation.model import HiveOrbit

USUAL_COST = 1.1  # energy for a unit of cargo, before the hauler has its own figures
FAINTEST = 0.02  # share of its appeal that an asteroid keeps under a fresh mark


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
        self.threshold = model.rng.uniform(*self.behaviour.hauler.follow_threshold)
        self.job: Job | None = None
        self.spent, self.carried = 0.0, 0.0  # energy and cargo of the last journeys
        self.way_home = 0.0  # energy to go home from the last asteroid with a full hold

    @property
    def reserve(self) -> float:
        """Energy that it never promises to others."""
        return max(self.behaviour.hauler.reserve * self.battery, self.behaviour.trips.margin * self.way_home)

    # --- where to wait -----------------------------------------------------------------------

    def choose_zone(self) -> bool:
        """Where cargo has been heard of, or near and rich asteroids. It follows the news with a probability
        that grows with the strongest sign (a response threshold), and an asteroid where another hauler was
        waiting has less appeal, until the mark that it left evaporates."""
        b, e = self.behaviour, self.environment
        near = 1 / (1 + self.distances() / b.trips.near)
        free = self._free()
        cargo, signs = np.zeros(len(e.asteroids)), np.zeros(len(e.asteroids))
        hold = self.engine.scenario.hulls["miner"].capacity
        for k, a in enumerate(e.asteroids.tolist()):
            amount, tick = self.waiting.get(a, (0.0, 0))
            if amount > 0 and a != self.body and self.tick - tick < b.news.waiting_expiry:
                trust = np.exp(-(self.tick - tick) / b.news.waiting_lifetime)
                cargo[k] = (amount + b.hauler.smallest_pickup) * trust * near[k] * free[k]
                signs[k] = amount / hold * trust * free[k]
        grades = np.array([self.settings.asteroids.expected_grade(e.spectral_class(a)) for a in e.asteroids.tolist()])
        guess = grades * near**2 * (e.asteroids != self.body) * free
        sign = signs.max()
        follow = self.model.rng.random() < sign**2 / (sign**2 + self.threshold**2)
        for weight in (cargo, guess) if follow else (guess, cargo):
            if weight.any() and self._leave_for(weight):
                self.enter(State.PATROLLING)
                return True
        return False

    def _free(self) -> NDArray[np.float64]:
        """How much of its appeal each asteroid keeps: little under a fresh mark, all of it when there is none."""
        ages = np.array([self.tick - self.marks.get(a, -np.inf) for a in self.environment.asteroids.tolist()])
        return np.maximum(1 - np.exp(-ages / self.behaviour.news.mark_lifetime), FAINTEST)

    def _leave_mark(self) -> None:
        """As the ants that mark the trails where it is not worth going."""
        if self.behaviour.news.marks and self.body in self.environment.asteroids:
            self.marks[self.body] = self.tick
            self.environment.leave_mark(self.body, self.tick)

    def _leave_for(self, weight: NDArray[np.float64]) -> bool:
        e, b = self.environment, self.behaviour
        n = min(b.trips.candidates, np.count_nonzero(weight))
        for a in self.model.rng.choice(e.asteroids, n, replace=False, p=weight / weight.sum()).tolist():
            trip = self.affordable(lambda pace, a=a: self.engine.estimate_trip(self.ship, a, pace),
                                   self.reserve, b.trips.paces)
            if self.engine.start(trip) is not None:
                return True
        return False

    def arrived(self) -> None:
        self.enter(State.LISTENING)
        self._leave_mark()
        self._measure_way_home()
        listeners = self.in_range("miner", "hauler")
        for need in self.needs.values() if listeners else ():
            self.send(Performative.INFORM, listeners, need)

    def _measure_way_home(self) -> None:
        hull = self.engine.scenario.hulls[self.hull]
        trip = self.engine.estimate_trip(self.ship, self.choose_home(), self.behaviour.trips.home_paces[1],
                                         mass=hull.empty_mass + hull.capacity)
        if trip is not None:
            self.way_home = trip.energy

    def work(self) -> None:
        b = self.behaviour
        if self.job is not None and not self.job.accepted and self.tick > self.job.expiry:
            self.job = None
        if self.state == State.LOADING:
            if self.tick - self.since >= b.hauler.loading:
                self._load()
        elif self.state == State.DOCKED:
            if not self.choose_zone():
                self.later()
        elif self.state == State.LISTENING and self.job is None:
            if (self.tick + self.ship) % b.news.beacon_interval == 0:
                self._leave_mark()
                self._measure_way_home()
            waited = self.tick - self.since
            crowded = self.need.queue >= b.hauler.long_queue
            patient_load = b.hauler.full_enough if crowded else b.hauler.patient_load
            if (self.load >= b.hauler.full_enough * self.capacity or self.energy < self.reserve
                    or (waited > b.hauler.patience and self.load > patient_load * self.capacity)):
                self.go_home()
            elif waited > b.hauler.patience and self.tick >= self.ready:
                self._move_on()
        elif self.state == State.IDLE and self.tick >= self.ready:
            self._move_on()

    def _move_on(self) -> None:
        if self.energy < self.reserve + self.behaviour.trips.home_margin:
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
        self.job = Job(m, action, other, answer, self.tick + self.behaviour.contracts.proposal_life)
        self.reply(m, Performative.PROPOSE, answer, reply_by=self.job.expiry)

    def _offer_transport(self, action: PickUp, miner: int) -> Offer | Reason:
        room = self.capacity - self.load
        if room < self.behaviour.hauler.smallest_pickup:
            return Reason.NO_HOLD
        duration, cost = 0, 0.0
        if not self._beside(miner):
            for pace in self.behaviour.trips.paces[:2]:
                trip = self.engine.estimate_meeting(self.ship, miner, pace)
                if trip is None:
                    return Reason.NO_ROUTE
                duration, cost = trip.duration, trip.energy * self.behaviour.trips.margin
                if cost + self.reserve <= self.energy:
                    break
        spare = self.energy - cost - self.reserve
        if spare < 0:
            return Reason.LOW_ENERGY
        cargo = min(room, action.cargo.amount + action.rate * duration)
        return Offer(self.tick + duration, cargo, min(action.energy / self._efficiency, spare))

    def _offer_rescue(self, action: Rescue, other: int) -> Offer | Reason:
        """Take the cargo of the other ship and go home, or hand over some of its own, which the
        other one brings home while this one goes on collecting. Worth it when the cargo moved
        and the value of the ship pay for the trip and for the energy given, part of which is lost."""
        e, b, s = self.engine, self.behaviour, self.engine.ships
        free = e.scenario.hulls[s.hull[other]].capacity - action.cargo.amount
        handed = min(self.load, free) if b.hauler.share_cargo else 0.0
        cargo = min(self.capacity - self.load, action.cargo.amount)
        if handed > max(cargo, b.hauler.smallest_pickup):
            cargo = -handed
        home, pace = self.stations_by_wait(other)[0], b.trips.home_paces[1]
        trip = e.estimate_meeting(self.ship, other, b.hauler.rescue_pace)
        theirs = trip and e.estimate_trip(other, home, pace, mass=s.mass[other] - cargo)
        ours = theirs and e.estimate_trip(other, home, pace, mass=s.mass[self.ship] + cargo)
        if trip is None or theirs is None or ours is None:
            return Reason.NO_ROUTE
        missing = b.trips.home_margin * theirs.energy + b.trips.home_spare - action.energy
        given = max(missing, b.trips.home_spare) / self._efficiency
        if self.energy < given + b.trips.home_margin * (trip.energy + ours.energy):
            return Reason.LOW_ENERGY  # it would need help as well
        usual_cost = self.spent / self.carried if self.carried > 1 else USUAL_COST
        cost = given + trip.energy + (ours.energy if cargo >= 0 else 0.0)
        if abs(cargo) * usual_cost + b.hauler.ship_value < cost:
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
        for pace in (self.behaviour.hauler.rescue_pace,) if rescue else self.behaviour.trips.paces[:2]:
            trip = self.engine.estimate_meeting(self.ship, job.other, pace)
            if trip is None:
                break
            if trip.energy * self.behaviour.trips.margin + job.offer.energy <= self.energy and self.engine.start(trip):
                self.enter(State.TO_RESCUE if rescue else State.TO_MINER)
                return
        self._fail(Reason.NO_ROUTE)

    def _load(self) -> None:
        """Take the cargo, or hand it over, and leave some energy."""
        job, transport = self.job, isinstance(self.job.action, PickUp)
        cargo = min(self.capacity - self.load, self.engine.cargo(job.other)) if transport else job.offer.cargo
        energy = min(job.offer.energy, max(self.energy - self.reserve, 0.0) if transport else self.energy)
        self.enter(State.LISTENING if transport else State.LEAVING if cargo >= 0 else State.IDLE)
        if not self.environment.exchange(self.ship, job.other, energy, cargo):
            self._fail(Reason.GONE)
            return
        self.carried += max(-cargo, 0.0)  # it will reach the station all the same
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

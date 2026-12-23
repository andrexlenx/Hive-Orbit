"""Miner: it explores and digs, like the bees of ABC. It exploits a site, tells how rich it is
and leaves it when it gets poor."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from .acl import Message, Protocol
from .contract_net import Initiator
from .ontology import Content, PickUp, Site
from .ship import ShipAgent, State

if TYPE_CHECKING:
    from .model import HiveOrbit


class Miner(ShipAgent):
    def __init__(self, model: HiveOrbit, ship: int) -> None:
        super().__init__(model, ship)
        self.threshold = model.rng.uniform(*self.rules.explore_threshold)
        self.transport = Initiator(self, "transport", lambda o: o.arrival)
        self.called = -self.rules.call_interval
        self.way_home = 0.0  # energy to go home with this load

    # --- where to dig ------------------------------------------------------------------------

    def value(self, asteroid: int) -> float:
        """How good a site is for the station: known, or guessed from its class."""
        c, site = self.environment.spectral_class(asteroid), self.sites.get(asteroid)
        useful = 0.3 + 0.7 * (c.metal * self.need.metal + (1 - c.metal) * self.need.silicate)
        if site is None:
            return c.expected_grade * useful
        age = self.tick - site.tick
        return site.grade * site.remaining * useful * float(np.exp(-age / self.rules.news_lifetime))

    def choose_site(self) -> bool:
        """Exploit with a probability that grows with the best site known (a response threshold),
        then draw a few candidates as ants do, and leave for the best one that is in reach."""
        r, rng, here = self.rules, self.model.rng, self.body
        near = 1 / (1 + self.distances() / r.near)
        others = [k for k, a in enumerate(self.environment.asteroids.tolist()) if a != here]
        value = np.array([self.value(a) for a in self.environment.asteroids.tolist()])
        known = [k for k in others if self._worth_a_visit(int(self.environment.asteroids[k]))]
        unknown = [k for k in others if int(self.environment.asteroids[k]) not in self.sites]
        best = max((value[k] for k in known), default=0.0)
        exploit = bool(known) and rng.random() < best**2 / (best**2 + self.threshold**2)
        if not unknown:
            exploit = bool(known)
        pool = known if exploit else unknown or others
        weight = value**r.exploit_exponent * near if exploit else value * near**2
        chances = weight[pool] / weight[pool].sum()
        drawn = rng.choice(pool, min(r.candidates, np.count_nonzero(chances)), replace=False, p=chances)
        trips = []
        for k in drawn.tolist():
            a = int(self.environment.asteroids[k])
            trip = self.affordable(lambda pace, a=a: self.engine.estimate_trip(self.ship, a, pace),
                                   r.miner_reserve * self.battery, r.paces)
            if trip is not None:
                trips.append((value[k] / trip.energy, trip))
        if not trips or self.engine.start(max(trips, key=lambda t: t[0])[1]) is None:
            return False
        self.enter(State.TO_SITE if exploit else State.EXPLORING)
        return True

    def _worth_a_visit(self, asteroid: int) -> bool:
        site = self.sites.get(asteroid)
        return site is not None and site.grade * site.remaining > 1.5 * self.rules.exhausted

    # --- on the ground -----------------------------------------------------------------------

    def arrived(self) -> None:
        self.enter(State.DIGGING)
        self.called = -self.rules.call_interval
        self._look_around()

    def _look_around(self) -> None:
        """Update the beacon and the cost of the way home."""
        self._mark(self.load)
        trip = self.engine.estimate_trip(self.ship, self.model.station.body, self.rules.home_paces[1])
        self.way_home = self.rules.miner_reserve * self.battery if trip is None else trip.energy

    def _mark(self, waiting: float) -> None:
        a = self.body
        site = Site(self.engine.scenario.bodies[a].name, *self.environment.survey(a), waiting, self.tick)
        self.sites[a], self.waiting[a] = site, (waiting, self.tick)
        if self.rules.beacons:
            self.environment.write_beacon(a, site)

    def work(self) -> None:
        if self.state in (State.DIGGING, State.FULL):
            self._dig()
        elif self.state in (State.IDLE, State.DOCKED) and self.tick >= self.ready:
            low = self.energy < self.rules.miner_reserve * self.battery + self.rules.home_spare
            if self.state == State.IDLE and low:
                self.go_home()
            elif not self.choose_site():
                self.later()

    def _dig(self) -> None:
        r, a = self.rules, self.body
        grade, remaining = self.environment.survey(a)
        if self.state == State.DIGGING:
            self.environment.dig(self.ship)
            if self.load >= self.capacity - 1e-9:
                self.enter(State.FULL)
        if (self.tick + self.ship) % r.beacon_interval == 0:
            self._look_around()
        self.transport.step()
        rate = r.dig_rate * grade * remaining
        if (r.transport and not self.transport.busy and self.tick - self.called >= r.call_interval
                and self.load + rate * r.call_ahead >= self.capacity):
            self._call_for_transport(rate)
        if self.transport.contract is not None:
            return  # somebody is coming, perhaps with some energy
        # the rules of survival, the most urgent first
        if self.energy < r.home_margin * self.way_home + r.home_spare:
            self._leave()
        elif self.transport.busy:
            return
        elif self.state == State.FULL and self.tick - self.since > r.self_delivery * r.transport:
            self._leave()
        elif grade * remaining < r.exhausted:
            if self.load > self.capacity / 2 or self.energy < r.miner_reserve * self.battery + r.home_margin:
                self._leave()
            else:
                self._mark(0.0)
                self.enter(State.IDLE)

    def _call_for_transport(self, rate: float) -> None:
        self.called = self.tick
        missing = self.battery - self.energy if self.energy < self.rules.recharge_below * self.battery else 0.0
        action = PickUp(self.engine.scenario.bodies[self.body].name, self.environment.cargo(self.ship), rate, missing)
        self.transport.call(action, self.in_range("hauler"))

    def _leave(self) -> None:
        self.stop()
        self._mark(0.0)
        self.enter(State.LEAVING)
        self.go_home()

    def stop(self) -> None:
        self.transport.cancel()

    # --- messages ------------------------------------------------------------------------------

    def handle(self, m: Message, content: Content) -> bool:
        if m.protocol == Protocol.CONTRACT_NET and m.conversation_id != self.rescue.conversation:
            if self.transport.handle(m, content) and self.state == State.FULL:
                self.enter(State.DIGGING)
                self._look_around()
            return True
        return super().handle(m, content)

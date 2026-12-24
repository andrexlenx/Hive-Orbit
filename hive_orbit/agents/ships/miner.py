"""Miner: it explores and digs, like the bees of ABC. It exploits a site, tells how rich it is
and leaves it when it gets poor."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

from hive_orbit.agents.messages.acl import Message, Protocol
from hive_orbit.agents.messages.contract_net import Initiator
from hive_orbit.agents.messages.ontology import Content, PickUp, Site

from .ship import ShipAgent, State

if TYPE_CHECKING:
    from hive_orbit.simulation.model import HiveOrbit


class Miner(ShipAgent):
    def __init__(self, model: HiveOrbit, ship: int) -> None:
        super().__init__(model, ship)
        self.threshold = model.rng.uniform(*self.behaviour.miner.explore_threshold)
        self.transport = Initiator(self, "transport", lambda o: o.arrival)
        self.called = -self.behaviour.miner.call_interval
        self.poor = 0.0  # yield below which a site is not worth it
        self.way_home = 0.0  # energy to go home with this load

    # --- where to dig ------------------------------------------------------------------------

    def value(self, asteroid: int) -> float:
        """How good a site is for the station: known, or guessed from its class."""
        c, site = self.environment.spectral_class(asteroid), self.sites.get(asteroid)
        useful = 0.3 + 0.7 * (c.metal * self.need.metal + (1 - c.metal) * self.need.silicate)
        if site is None:
            return self.settings.asteroids.expected_grade(c) * useful
        age = self.tick - site.tick
        return site.grade * site.remaining * useful * float(np.exp(-age / self.behaviour.news.lifetime))

    def choose_site(self) -> bool:
        """Exploit with a probability that grows with the best site known (a response threshold),
        then draw a few candidates as ants do, and leave for the best one that is in reach. If
        there is none, because others are already there, look elsewhere: a miner that waits at
        a terminal for a place blocks everybody."""
        b, here = self.behaviour, self.body
        self._compare_sites()
        near = 1 / (1 + self.distances() / b.trips.near)
        asteroids = self.environment.asteroids.tolist()
        value = np.array([self.value(a) for a in asteroids])
        others = [k for k, a in enumerate(asteroids) if a != here]
        known = [k for k in others if self._worth_a_visit(asteroids[k])]
        unknown = [k for k in others if asteroids[k] not in self.sites]
        best = max((value[k] for k in known), default=0.0)
        exploit = bool(known) and self.model.rng.random() < best**2 / (best**2 + self.threshold**2)
        visit = (State.TO_SITE, known, value**b.miner.exploit_exponent * near)
        explore = (State.EXPLORING, unknown, value * near**2)
        anywhere = (State.EXPLORING, others, value * near**2)
        first, second = (visit, explore) if exploit or not unknown else (explore, visit)
        for state, pool, weight in (first, second, anywhere):
            if pool and self._leave_for(pool, value, weight):
                self.enter(state)
                return True
        return False

    def _leave_for(self, pool: list[int], value: NDArray[np.float64], weight: NDArray[np.float64]) -> bool:
        b = self.behaviour
        chances = weight[pool] / weight[pool].sum()
        drawn = self.model.rng.choice(pool, min(b.trips.candidates, np.count_nonzero(chances)), replace=False,
                                      p=chances)
        trips = []
        for k in drawn.tolist():
            a = int(self.environment.asteroids[k])
            trip = self.affordable(lambda pace, a=a: self.engine.estimate_trip(self.ship, a, pace),
                                   b.miner.reserve * self.battery, b.trips.paces)
            if trip is not None:
                trips.append((value[k] / trip.energy, trip))
        return bool(trips) and self.engine.start(max(trips, key=lambda t: t[0])[1]) is not None

    def _worth_a_visit(self, asteroid: int) -> bool:
        site = self.sites.get(asteroid)
        return site is not None and site.grade * site.remaining > 1.5 * self.poor

    # --- on the ground -----------------------------------------------------------------------

    def arrived(self) -> None:
        self.enter(State.DIGGING)
        self.called = -self.behaviour.miner.call_interval
        self._look_around()

    def _look_around(self) -> None:
        """Update the beacon, what it expects elsewhere and the cost of the way home."""
        self._mark(self.load)
        self._compare_sites()
        trip = self.engine.estimate_trip(self.ship, self.choose_home(), self.behaviour.trips.home_paces[1])
        self.way_home = self.behaviour.miner.reserve * self.battery if trip is None else trip.energy

    def _compare_sites(self) -> None:
        """A site is poor in comparison with the others (the marginal value theorem of foraging):
        when the best ones run out, the ones left behind are worth a visit again."""
        asteroids, e = self.settings.asteroids, self.environment
        yields = [site.grade * site.remaining if (site := self.sites.get(a)) else
                  asteroids.expected_grade(e.spectral_class(a))
                  for a in e.asteroids.tolist()]
        miner = self.behaviour.miner
        self.poor = max(miner.poor * sum(yields) / len(yields), miner.poorest)

    def _mark(self, waiting: float) -> None:
        a = self.body
        site = Site(self.engine.scenario.bodies[a].name, *self.environment.survey(a), waiting, self.tick)
        self.sites[a], self.waiting[a] = site, (waiting, self.tick)
        if self.behaviour.news.beacons:
            self.environment.write_beacon(a, site)

    def work(self) -> None:
        if self.state in (State.DIGGING, State.FULL):
            self._dig()
        elif self.state in (State.IDLE, State.DOCKED) and self.tick >= self.ready:
            low = self.energy < self.behaviour.miner.reserve * self.battery + self.behaviour.trips.home_spare
            if self.state == State.IDLE and low:
                self.go_home()
            elif not self.choose_site():
                self.later()

    def _dig(self) -> None:
        b, a = self.behaviour, self.body
        grade, remaining = self.environment.survey(a)
        if self.state == State.DIGGING:
            self.environment.dig(self.ship)
            if self.load >= self.capacity - 1e-9:
                self.enter(State.FULL)
        if (self.tick + self.ship) % b.news.beacon_interval == 0:
            self._look_around()
        self.transport.step()
        rate = self.settings.mining.dig_rate * grade * remaining
        if (b.contracts.transport and not self.transport.busy and self.tick - self.called >= b.miner.call_interval
                and self.load + rate * b.miner.call_ahead >= self.capacity):
            self._call_for_transport(rate)
        if self.transport.contract is not None:
            return  # somebody is coming, perhaps with some energy
        # the rules of survival, the most urgent first
        if self.energy < b.trips.home_margin * self.way_home + b.trips.home_spare:
            self._leave()
        elif self.transport.busy:
            return
        elif self.state == State.FULL and self.tick - self.since > b.miner.self_delivery * b.contracts.transport:
            self._leave()
        elif grade * remaining < self.poor:
            if self.load > self.capacity / 2 or self.energy < b.miner.reserve * self.battery + b.trips.home_margin:
                self._leave()
            else:
                self._mark(0.0)
                self.enter(State.IDLE)

    def _call_for_transport(self, rate: float) -> None:
        self.called = self.tick
        low = self.energy < self.behaviour.miner.recharge_below * self.battery
        missing = self.battery - self.energy if low else 0.0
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

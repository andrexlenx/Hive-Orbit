"""Founder: the station that has built it tells it where to go. There it opens, and becomes a
station itself."""

from __future__ import annotations

from hive_orbit.agents.messages.ontology import Content, Found

from .ship import ShipAgent, State


class Founder(ShipAgent):
    site = -1  # a body, -1 until it is told

    @property
    def opened(self) -> float:
        """How far it is from being a station, from 0 to 1."""
        time = max(self.settings.stations.unfolding, 1)
        return min((self.tick - self.since) / time, 1.0) if self.state == State.OPENING else 0.0

    def hear(self, content: Content) -> None:
        if isinstance(content, Found):
            self.site = self.environment.names.get(content.place, -1)

    def recovered(self) -> None:
        self.enter(State.IDLE)

    def arrived(self) -> None:
        self.enter(State.OPENING)

    def work(self) -> None:
        if self.state == State.IDLE and self.site >= 0 and self.tick >= self.ready:
            trip = self.affordable(lambda pace: self.engine.estimate_trip(self.ship, self.site, pace), 0.0,
                                   self.behaviour.founder.paces)
            if self.engine.start(trip) is not None:
                self.enter(State.TO_PLACE)
            else:
                self.later()
        elif self.state == State.OPENING and self.tick - self.since >= self.settings.stations.unfolding:
            self.model.open_station(self)

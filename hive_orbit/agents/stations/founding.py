"""New stations: each one decides by itself, because it pays by itself."""

from __future__ import annotations

from typing import TYPE_CHECKING

from hive_orbit.agents.messages.acl import Performative
from hive_orbit.agents.messages.ontology import Found

if TYPE_CHECKING:
    from .station import Station

STATION_NAME = "MegaStation"  # followed by a number, from the second one on


class Founding:
    def __init__(self, station: Station) -> None:
        self.station = station
        self.last = -station.behaviour.station.founding_pause  # by any station, as far as it knows

    def possible(self) -> bool:
        """Whether nobody is founding another station, and there is still time and room for it."""
        s, b, rules = self.station, self.station.behaviour.station, self.station.settings.stations
        env = s.environment
        return (rules.founding and len(s.model.stations) < rules.most_stations
                and len(s.engine.ring.free()) >= b.founding_slots
                and s.tick - self.last >= b.founding_pause
                and not any(ship < 0 or ship in s.model.ships for ship in env.founders.values())
                and (bool(env.founders) or s.engine.find_place() is not None))

    def keep_place(self) -> int:
        """Choose where the new station will be, and tell the others. If a founder was lost on its
        way, its place is still free."""
        s, env = self.station, self.station.environment
        site = next(iter(env.founders), -1)
        if site < 0:
            name = f"{STATION_NAME}-{len(s.model.stations) + 1}"
            site = s.engine.add_site(name, s.engine.find_place())
            env.names[name] = site
        env.founders[site] = -1
        self.last = s.tick
        others = [name for name in s.model.stations if name != s.name]
        if others:
            s.send(Performative.INFORM, others, self._place(site))
        return site

    def send_off(self, ship: int, site: int) -> None:
        """The founder is ready: tell it where to go."""
        self.station.environment.founders[site] = ship
        self.station.send(Performative.INFORM, [self.station.model.name_of(ship)], self._place(site))

    def _place(self, site: int) -> Found:
        return Found(self.station.name, self.station.engine.bodies.bodies[site].name)

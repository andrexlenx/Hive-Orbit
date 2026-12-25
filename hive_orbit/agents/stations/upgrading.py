"""The levels of a station: it saves for an upgrade as for a ship, then it closes while it changes shape.

An upgrade is an investment. Each level makes more material out of the same ore, so the station
compares what the upgrade costs with what it would give back, from the ore that has arrived lately.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .station import Station

SPAN = 1000  # ticks: the stimulus is the share of its cost that an upgrade gives back in this time


class Upgrading:
    def __init__(self, station: Station) -> None:
        self.station = station
        self.last = -station.behaviour.station.upgrade_pause
        self.done = 0  # upgrades so far
        self.inflow = 0.0  # ore per tick, smoothed
        self.closed = False  # from the end of the work until the new terminals open
        self._empty_since = -1  # tick at which the last ship has left, once closed
        self._delivered = 0.0  # at the last measure

    @property
    def level(self) -> int:
        """From 1."""
        return self.station.harbor.level

    @property
    def complete(self) -> bool:
        """Whether there is nothing left to upgrade."""
        rules = self.station.settings.stations
        return not rules.upgrading or self.level >= rules.last_level

    @property
    def progress(self) -> float:
        """Of the change of shape, from 0 to 1."""
        if self._empty_since < 0:
            return 0.0
        return min((self.station.tick - self._empty_since) / max(self.station.settings.stations.refit_time, 1), 1.0)

    def measure_ore(self, ticks: int) -> None:
        delivered = float(self.station.warehouse.delivered.sum())
        self.inflow += 0.05 * ((delivered - self._delivered) / ticks - self.inflow)
        self._delivered = delivered

    def possible(self) -> bool:
        s = self.station
        return (not self.complete and not self.closed
                and s.tick - self.last >= s.behaviour.station.upgrade_pause
                and all(w.what != "upgrade" for w in s.production.works.values()))

    def stimulus(self) -> float:
        """How fast the next level pays for itself. 0 while the station lacks the energy, and if the
        ring is so far ahead that the material would come too late."""
        if not self.possible():
            return 0.0
        s, b, rules = self.station, self.station.behaviour.station, self.station.settings.stations
        product, collector = rules.upgrades[f"level_{self.level + 1}"], rules.costs.collector
        cost = product.metal + product.silicate
        gain = rules.yields[self.level] - rules.yields[self.level - 1]  # material for each unit of ore
        share = len(s.engine.ring.free()) / len(s.model.stations)  # of the slots, that this station will fill
        if (not s.production.has_energy("upgrade")
                or gain * share * (collector.metal + collector.silicate) <= b.upgrade_return * cost):
            return 0.0
        return SPAN * self.inflow * gain / max(cost, 1e-6)

    def close(self) -> None:
        """The work in the bay is done. No ship docks and nothing is built until the station has its new shape."""
        self.closed = True

    def step(self) -> None:
        """Wait for the ships at the terminals to leave, then change shape."""
        s = self.station
        if not self.closed or s.terminals.assigned or s.production.works or not s.harbor.quiet:
            return
        if self._empty_since < 0:
            self._empty_since = s.tick
        if s.tick - self._empty_since >= s.settings.stations.refit_time and s.engine.upgrade(s.body):
            self.closed, self._empty_since, self.last = False, -1, s.tick
            self.done += 1

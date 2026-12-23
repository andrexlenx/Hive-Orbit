"""Placeholder pilot: ships shuttle between the station and random asteroids. Haulers collect
the cargo of the miners they find at work, or load at an asteroid by themselves.

The cargo they deliver becomes collectors for the Dyson ring. It shows what the physics can
do: queues, docking, derelicts and their recovery, the ring that fills up. The Mesa agents
will replace it, with messages in place of the shortcuts taken here.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from physics import Engine, Event, Trip
from physics.ships import ShipStatus

MINING, SERVICE = (30, 120), (40, 80)  # ticks spent at an asteroid and in a terminal
LOADING = 40  # ticks a hauler spends behind a miner
MINERS_COMPARED = 3  # miners at work among which a hauler picks the cheapest to reach
RETRY = 20  # ticks before asking again for something that is not possible now
CALL_INTERVAL = 50  # ticks between two calls for help of a derelict
PACES = (0.8, 0.6, 0.4, 0.3, 0.2)
PICK_UP_PACE = 0.6
OUTWARD_SPARE = 0.55  # share of the battery kept on the way out
KEPT = 0.4  # share of the battery that a hauler keeps for the way back when it recharges a miner
FAULT_CHANCE = 0.04  # that a battery leaks on the way back: the ship will not make it
RESCUE_PACE = 0.4
COLLECTOR_COST = 4.0  # cargo needed to build a collector
COLLECTOR_PACE = 0.6
SLOTS_COMPARED = 4  # free slots among which a collector picks the cheapest to reach
SAFETY = 1.15  # energy asked and kept, as a multiple of the estimate


@dataclass(frozen=True)
class Rescue:
    trip: Trip
    energy: float  # that the hauler gives
    cargo: float  # that it takes


class Shuttle:
    def __init__(self, engine: Engine, seed: int) -> None:
        self.engine = engine
        self.rng = np.random.default_rng([seed, 1])
        kinds = [b.kind for b in engine.scenario.bodies]
        self.station = kinds.index("station")
        self.asteroids = np.flatnonzero(np.array(kinds) == "asteroid")
        # staggered, so that they do not all leave together
        self.ready = self.rng.integers(1, MINING[1], len(engine.ships))
        self.waiting: list[int] = [i for i in range(len(engine.ships)) if engine.ships.body[i] == self.station]
        self.rescues: dict[int, Rescue] = {}  # by hauler
        self.material = 2 * COLLECTOR_COST  # cargo in the warehouse of the station
        self.spent, self.delivered = 0.0, 0.0  # energy and cargo of the normal trips so far

    def step(self) -> list[Trip]:
        """Give orders to the ships that need them. Call it once per tick, before the engine."""
        started = self._call_to_terminals()
        self._build_collector()
        e, s = self.engine, self.engine.ships
        for i in np.flatnonzero(s.status == ShipStatus.DERELICT).tolist():
            if (e.tick + i) % CALL_INTERVAL == 0:
                started += self._recover(i)
        idle = (self.ready <= e.tick) & np.isin(
            s.status, (ShipStatus.IN_FLIGHT, ShipStatus.PARKED, ShipStatus.DOCKED)
        )
        for i in np.flatnonzero(idle).tolist():
            if i in e.trips or i in self.rescues or i in self.waiting or self.ready[i] > e.tick:
                continue  # the last case is a miner that has just been asked to wait
            trip = self._send(i)
            self.ready[i] = e.tick + RETRY
            if trip is not None:
                started.append(trip)
        return started

    def handle(self, events: list[Event]) -> list[Trip]:
        """React to what happened in the tick."""
        s, started = self.engine.ships, []
        station = self.engine.scenario.bodies[self.station].name
        for x in events:
            if x.kind == "arrival" and x.data["body"] == station:
                self.waiting.append(x.ship)
            elif x.kind == "arrival":
                self.ready[x.ship] = x.tick + self.rng.integers(*MINING)
            elif x.kind == "docking":
                self.material += self.engine.cargo(x.ship)
                self.ready[x.ship] = x.tick + self.rng.integers(*SERVICE)
            elif x.kind == "meeting":
                if x.ship not in self.rescues:
                    self._load(x.ship, x.data["other"])
                    continue
                rescue = self.rescues.pop(x.ship)
                self.engine.exchange(x.ship, x.data["other"], rescue.energy, rescue.cargo)
                for i in (x.data["other"], x.ship):
                    trip = self.engine.go_to(i, self.station, RESCUE_PACE)
                    self.ready[i] = x.tick + RETRY
                    if trip is not None:
                        started.append(trip)
            elif x.kind in ("derelict", "impact", "left_world"):
                self.rescues.pop(x.ship, None)
        for i in [i for i in self.rescues if i not in self.engine.trips]:
            del self.rescues[i]
        self.waiting = [i for i in self.waiting if s.body[i] == self.station]
        return started

    def _call_to_terminals(self) -> list[Trip]:
        """First come, first served."""
        e, started = self.engine, []
        harbor = e.harbors[self.station]
        callable_now = set(e.queue(self.station))
        for i in [i for i in self.waiting if i in callable_now]:
            for terminal in np.flatnonzero(harbor.terminals < 0).tolist():
                trip = e.dock(i, terminal)
                if trip is not None:
                    self.waiting.remove(i)
                    started.append(trip)
                    break
        return started

    def _build_collector(self) -> None:
        """One more collector, as long as there are material and a slot for it."""
        e = self.engine
        if e.ring is None or self.material < COLLECTOR_COST:
            return
        if len(e.ring.free()) and e.build(self.station, "collector") is not None:
            self.material -= COLLECTOR_COST
            self.ready = np.append(self.ready, e.tick + RETRY)

    def _pick_up(self, i: int) -> Trip | None:
        """Send a hauler to a miner at work, which waits for it."""
        e, s = self.engine, self.engine.ships
        miners = [m for m in np.flatnonzero((s.status == ShipStatus.PARKED) & np.isin(s.body, self.asteroids)).tolist()
                  if s.hull[m] == "miner" and m not in e.trips and not np.any(s.partner == m)]
        chosen = self.rng.permutation(miners)[:MINERS_COMPARED].tolist()
        trips = [t for m in chosen if (t := e.estimate_meeting(i, m, PICK_UP_PACE)) is not None]
        trip = min(trips, key=lambda t: t.energy, default=None)
        if trip is None or trip.energy > (1 - OUTWARD_SPARE) * s.energy[i]:
            return None
        self.ready[trip.partner] = trip.arrival + LOADING
        return e.start(trip)

    def _load(self, i: int, miner: int) -> None:
        """The miner has filled its hold meanwhile. It gets energy for its cargo and goes on digging."""
        e, s = self.engine, self.engine.ships
        hull = e.scenario.hulls[s.hull[miner]]
        s.mass[miner] = hull.empty_mass + hull.capacity
        missing = (s.energy_capacity[miner] - s.energy[miner]) / e.scenario.parameters.transfer_efficiency
        energy = min(missing, max(s.energy[i] - KEPT * s.energy_capacity[i], 0.0))
        e.exchange(i, miner, energy, min(e.cargo(miner), e.scenario.hulls[s.hull[i]].capacity - e.cargo(i)))
        self.ready[i] = e.tick + LOADING
        self.ready[miner] = e.tick + LOADING + self.rng.integers(*MINING)

    def _to_the_ring(self, i: int) -> Trip | None:
        """The cheapest to reach among a few free slots."""
        e, free = self.engine, self.engine.ring.free()
        slots = self.rng.choice(free, min(SLOTS_COMPARED, len(free)), replace=False).tolist()
        trips = [t for slot in slots if (t := e.estimate_slot(i, slot, COLLECTOR_PACE)) is not None]
        return e.start(min(trips, key=lambda t: t.energy)) if trips else None

    def _send(self, i: int) -> Trip | None:
        e, s = self.engine, self.engine.ships
        hull = e.scenario.hulls[s.hull[i]]
        if hull.collector:
            return self._to_the_ring(i)
        target, leaving_asteroid = self.station, False
        if s.status[i] == ShipStatus.DOCKED:
            s.energy[i], s.mass[i] = s.energy_capacity[i], hull.empty_mass
            if s.hull[i] == "hauler" and (trip := self._pick_up(i)) is not None:
                self.spent += trip.energy
                return trip
            target = int(self.rng.choice(self.asteroids))
        elif s.status[i] == ShipStatus.PARKED:
            if s.partner[i] < 0:  # it loaded by itself
                s.mass[i] = hull.empty_mass + hull.capacity
            leaving_asteroid = True
        # the fastest pace that leaves half of the battery on the way out, a little on the way back
        spare = OUTWARD_SPARE if target != self.station else 0.05
        for pace in PACES[int(self.rng.integers(len(PACES) - 1)):]:
            plan = e.estimate_trip(i, target, pace)
            if plan is None:
                break  # something is in the way: going slower would not help
            if plan.energy <= s.energy[i] - spare * s.energy_capacity[i]:
                self.spent += plan.energy
                self.delivered += e.cargo(i) * leaving_asteroid
                if leaving_asteroid and self.rng.random() < FAULT_CHANCE:
                    s.energy[i] = plan.energy * self.rng.uniform(0.3, 0.8)
                return e.start(plan)
        return None

    def _recover(self, derelict: int) -> list[Trip]:
        """The nearest hauler in range that gains from it goes to help."""
        e, s = self.engine, self.engine.ships
        if np.any(s.partner == derelict):
            return []
        for i in e.neighbors(derelict, e.scenario.parameters.communication_radius):
            if s.hull[i] != "hauler" or s.partner[i] >= 0 or s.status[i] != ShipStatus.IN_FLIGHT:
                continue
            rescue = self._offer(i, derelict)
            if rescue is not None and (trip := e.start(rescue.trip)) is not None:
                self.rescues[i] = rescue
                return [trip]
        return []

    def _offer(self, i: int, derelict: int) -> Rescue | None:
        """What a hauler would give and take, or None if it is not worth it.

        Worth it when c * e + V >= E_dev + q / eta: the cargo recovered plus the value of the
        ship pay for the detour and for the energy given, most of which arrives.
        """
        e, s, p = self.engine, self.engine.ships, self.engine.scenario.parameters
        hull = e.scenario.hulls[s.hull[i]]
        cargo = min(hull.capacity - e.cargo(i), e.cargo(derelict))
        trip = e.estimate_meeting(i, derelict, RESCUE_PACE)
        light = e.estimate_trip(derelict, self.station, RESCUE_PACE, mass=s.mass[derelict] - cargo)
        back = e.estimate_trip(derelict, self.station, RESCUE_PACE, mass=s.mass[i] + cargo)
        if trip is None or light is None or back is None:
            return None
        given = max(SAFETY * light.energy - s.energy[derelict], 0.0) / p.transfer_efficiency
        detour = trip.energy + back.energy
        if s.energy[i] < given + SAFETY * detour:
            return None  # it would become a derelict as well
        usual_cost = self.spent / max(self.delivered, 1.0)  # of delivering a unit of cargo
        if cargo * usual_cost + p.ship_value < detour + given:
            return None
        return Rescue(trip, given, cargo)

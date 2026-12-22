"""The engine: what agents can read and ask, and the cycle that advances the world."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from . import docking, motion
from .contacts import Contacts, losses
from .control import Control
from .geometry import polar, turn_between
from .guidance import GRID, Planner, Target, around
from .integrator import advance
from .legs import Leg, Trip, join, line
from .orbits import Vectors, mean_motion, relative_state
from .scenario import Scenario
from .ships import ShipStatus
from .swarm import APPROACH_HEIGHT, GATE_HEIGHT
from .world import FIXED, GONE, GUIDED_PACE, STILL, Event, World

BERTH_SPACING = 2.6  # between the centres of two ships parked side by side
MEETING_GAP = 0.4  # between two hulls that exchange energy or cargo
MEETING_HORIZON = 2000  # a ship does not chase a derelict for longer than this
MISSED = 1.0  # from its place: farther than this, the ship has not arrived
BAY_CLEARANCE = 1.5  # nothing nearer than this to the centre of the bay when a ship appears


class Engine:
    def __init__(self, scenario: Scenario) -> None:
        self.world = w = World(scenario)
        # the same objects as in the world, for those who use the engine
        self.scenario, self.bodies, self.ships = w.scenario, w.bodies, w.ships
        self.trips, self.harbors, self.ring = w.trips, w.harbors, w.ring
        self.planner = Planner(self.bodies)
        self._control = Control(w)
        self._contacts = Contacts(w)
        for initial in scenario.ships:
            i = self.bodies.index[initial.parent]
            if initial.orbit is None:
                self.add_parked_ship(initial.hull, i)
                continue
            o = initial.orbit
            n = o.direction * mean_motion(self.bodies.mu[i], o.a)
            p, v = relative_state(o.a, o.e, o.omega, o.m0, n, 0.0)
            c, vc = self.bodies.state(0.0, i)
            self.add_ship(initial.hull, c[0] + p, vc[0] + v)

    @property
    def tick(self) -> int:
        return self.world.tick

    @property
    def harvested(self) -> float:
        """Energy gathered by the collectors so far."""
        return self.world.harvested

    # --- adding ships -----------------------------------------------------------------

    def add_ship(self, hull: str, pos: np.ndarray, vel: np.ndarray) -> int:
        h = self.scenario.hulls[hull]
        return self.ships.add(
            hull, np.asarray(pos, float), np.asarray(vel, float), h.empty_mass, h.radius, h.energy_capacity
        )

    def add_parked_ship(self, hull: str, body: int, angle: float | None = None) -> int:
        """Add a ship beside a body. At a station it takes the first free waiting slot; at an
        asteroid it stops in the direction `angle`."""
        c, vc = self.bodies.state(float(self.tick), body)
        slot = None
        if body in self.harbors:
            free = np.argwhere(self.harbors[body].slots.T == docking.FREE)
            if len(free) == 0:
                raise ValueError("the waiting area is full")
            slot = (int(free[0][1]), int(free[0][0]))
            offset = docking.slot_position(*slot)
        else:
            r = self.planner.berth_distance(body, self.scenario.hulls[hull].radius)
            offset = polar(r, angle or 0.0)
        i = self.add_ship(hull, c[0] + offset, vc[0])
        if slot:
            self.harbors[body].slots[slot] = i
        self.world.rest(i, ShipStatus.PARKED, offset, body)
        return i

    def build(self, station: int, hull: str) -> int | None:
        """A new ship appears in the construction bay, docked. None if the bay is not empty."""
        harbor, place = self.harbors[station], polar(docking.BAY_DISTANCE, docking.BAY_DIRECTION)
        c, vc = self.bodies.state(float(self.tick), station)
        near = np.linalg.norm(self.ships.pos - c[0] - place, axis=1) < BAY_CLEARANCE
        if harbor.bay != docking.FREE or near.any():
            return None
        i = self.add_ship(hull, c[0] + place, vc[0])
        self.ships.heading[i] = docking.BAY_DIRECTION
        self.world.rest(i, ShipStatus.DOCKED, place, station)
        harbor.bay = i
        self.world.pending.append(Event(self.tick, "built", i, {"body": self.bodies.bodies[station].name}))
        return i

    # --- what agents can read ---------------------------------------------------------

    def neighbors(self, ship: int, radius: float) -> list[int]:
        """Other ships within `radius`, nearest first."""
        d = np.linalg.norm(self.ships.pos - self.ships.pos[ship], axis=1)
        order = np.argsort(d, kind="stable")
        lost = self.ships.status == ShipStatus.LOST
        return [int(i) for i in order if i != ship and d[i] <= radius and not lost[i]]

    def sites(self, asteroid: int) -> int:
        """How many ships can work on an asteroid at the same time."""
        return self.world.sites(asteroid)

    def cargo(self, ship: int) -> float:
        return self.world.cargo(ship)

    def queue(self, station: int) -> list[int]:
        """Ships that wait in the first ring, those that can be called to a terminal."""
        s = self.ships
        return [int(i) for i in self.harbors[station].slots[:, 0]
                if i >= 0 and s.status[i] == ShipStatus.PARKED and i not in self.trips]

    def estimate_trip(self, ship: int, target: int, pace: float, mass: float | None = None) -> Trip | None:
        """Plan a trip to a body without leaving: duration and energy are those of the real one.

        `pace` is the share of the thrust to use, in (0, 1]: slower trips cost less. `mass`
        asks what the trip would cost with another load. None if no route exists right now.
        """
        if self.bodies.mu[target] > 0:
            raise ValueError("ships can only stop beside asteroids and stations")
        distance = self.planner.berth_distance(target, self.ships.radius[ship])

        def states(t: NDArray[np.int64]) -> tuple[Vectors, Vectors]:
            p, v = self.bodies.state(t.astype(float), target)
            return p[:, 0], v[:, 0]

        if target in self.harbors:
            columns = np.array([polar(1.0, a) for a in docking.COLUMNS])

            def places(side: Vectors, arrival: int) -> list[Vectors]:
                harbor = self.harbors[target]
                return [distance * columns[c] for c in np.argsort(-(columns @ side), kind="stable")
                        if harbor.open_ring(int(c), arrival) is not None]
        else:
            taken = self.world.berths(target, but=ship)
            if len(taken) >= self.world.sites(target):
                return None

            def places(side: Vectors, arrival: int) -> list[Vectors]:
                return around(side, distance, taken, BERTH_SPACING)

        return self._plan(ship, Target(states, distance, places, target), pace, mass)

    def estimate_meeting(self, ship: int, other: int, pace: float) -> Trip | None:
        """Plan a trip that ends beside a derelict."""
        s = self.ships
        if s.status[other] != ShipStatus.DERELICT or ship == other:
            return None
        if self.world.helper(other) not in (-1, ship):
            return None  # somebody else is taking care of it
        distance = float(s.radius[ship] + s.radius[other] + MEETING_GAP)

        def places(side: Vectors, arrival: int) -> list[Vectors]:
            return around(side, distance, np.zeros((0, 2)), 0.0)

        target = Target(lambda t: self._drift(other, t), distance, places, horizon=MEETING_HORIZON)
        return self._plan(ship, target, pace, None, partner=other)

    def estimate_slot(self, ship: int, slot: int, pace: float) -> Trip | None:
        """Plan the trip of a collector to a slot of the Dyson ring. None if it is held."""
        ring = self.ring
        if ring is None or not self.scenario.hulls[self.ships.hull[ship]].collector:
            raise ValueError("only collectors go to the Dyson ring, if there is one")
        if ring.slots[slot] not in (docking.FREE, ship):
            return None
        target = Target(
            lambda t: ring.state(slot, t, GATE_HEIGHT), 0.0, lambda side, arrival: [np.zeros(2)],
            closer=(ring.parent, ring.radius + APPROACH_HEIGHT),
        )
        return self._plan(ship, target, pace, None, ring_slot=slot)

    def power(self) -> float:
        """Energy that the collectors gather in a tick."""
        s = self.ships
        open_ = s.opening[s.status == ShipStatus.INSTALLED].sum()
        return float(open_) * self.scenario.parameters.collector_power

    # --- what agents can ask ----------------------------------------------------------

    def go_to(self, ship: int, target: int, pace: float) -> Trip | None:
        """Leave for a body: the same as estimating the trip and starting it."""
        return self.start(self.estimate_trip(ship, target, pace))

    def meet(self, ship: int, other: int, pace: float) -> Trip | None:
        """Leave for a derelict and stop beside it."""
        return self.start(self.estimate_meeting(ship, other, pace))

    def go_to_slot(self, ship: int, slot: int, pace: float) -> Trip | None:
        """Leave for a slot of the Dyson ring."""
        return self.start(self.estimate_slot(ship, slot, pace))

    def start(self, trip: Trip | None) -> Trip | None:
        """Leave with an estimate made in this same tick. The place at the arrival is reserved
        from now on. None if the estimate is old or another ship took the place meanwhile."""
        if trip is None or trip.start != self.tick or not self._still_free(trip):
            return None
        s, i = self.ships, trip.ship
        self.world.abandon(i)
        s.status[i] = ShipStatus.IN_FLIGHT
        s.partner[i] = trip.partner
        if trip.slot is not None:
            harbor = self.harbors[trip.target]
            harbor.slots[trip.slot] = i
            harbor.inbound[i] = trip.arrival
        if trip.ring_slot >= 0:
            self.ring.slots[trip.ring_slot] = i
        self.trips[i] = trip
        return trip

    def _still_free(self, trip: Trip) -> bool:
        if trip.slot is not None:
            return self.harbors[trip.target].open_ring(trip.slot[0], trip.arrival) == trip.slot[1]
        if trip.ring_slot >= 0:
            return self.ring.slots[trip.ring_slot] in (docking.FREE, trip.ship)
        if trip.partner >= 0:
            alone = self.world.helper(trip.partner) in (-1, trip.ship)
            return self.ships.status[trip.partner] == ShipStatus.DERELICT and alone
        taken = self.world.berths(trip.target, but=trip.ship)
        near = len(taken) and np.linalg.norm(taken - trip.offset, axis=1).min() < BERTH_SPACING
        return len(taken) < self.world.sites(trip.target) and not near

    def dock(self, ship: int, terminal: int) -> Trip | None:
        """Move from the first ring of the waiting area into a terminal. None if the terminal
        is held or the way is not clear yet."""
        s, station = self.ships, int(self.ships.body[ship])
        harbor = self.harbors.get(station)
        slot = harbor.slot_of(ship) if harbor else None
        if slot is None or slot[1] != 0 or s.status[ship] != ShipStatus.PARKED or ship in self.trips:
            return None
        if harbor.terminals[terminal] != docking.FREE:
            return None
        leg = docking.way_to_terminal(slot[0], terminal, self.world.guided_limit(ship))
        return self._guided_trip(ship, station, leg, terminal=terminal)

    def exchange(self, ship: int, other: int, energy: float, cargo: float) -> bool:
        """Give energy to a derelict and take cargo from it. Part of the energy is lost on
        the way. False, and nothing happens, if the two are not side by side or lack either."""
        s = self.ships
        beside = s.status[ship] == ShipStatus.PARKED and s.partner[ship] == other
        if not beside or s.status[other] != ShipStatus.DERELICT:
            return False
        hold = self.scenario.hulls[s.hull[ship]].capacity - self.world.cargo(ship)
        eps = 1e-9
        if not (0 <= energy <= s.energy[ship] + eps and 0 <= cargo <= min(hold, self.world.cargo(other)) + eps):
            return False
        s.energy[ship] = max(s.energy[ship] - energy, 0.0)
        received = energy * self.scenario.parameters.transfer_efficiency
        s.energy[other] = min(s.energy[other] + received, s.energy_capacity[other])
        s.mass[ship] += cargo
        s.mass[other] -= cargo
        if energy > 0:
            s.status[other] = ShipStatus.IN_FLIGHT
        self.world.pending.append(Event(self.tick, "exchange", ship, {
            "other": other, "energy": float(energy), "cargo": float(cargo),
        }))
        return True

    # --- the update cycle -------------------------------------------------------------

    def step(self) -> list[Event]:
        """One tick: guide and integrate the ships, then contacts, arrivals and losses."""
        ships = self.ships
        events, self.world.pending = self.world.pending, []
        self._advance_queues()
        events += self._control.guide()
        before = ships.pos.copy()
        flying = np.flatnonzero(~np.isin(ships.status, FIXED + GONE) | self.world.has_trip())
        if flying.size:
            ships.pos[flying], ships.vel[flying] = advance(
                self.bodies, ships.pos[flying], ships.vel[flying], ships.thrust[flying], float(self.tick)
            )
            motion.turn(self.world, flying)
        motion.face_asteroids(self.world)
        self.world.tick += 1
        motion.follow_hosts(self.world)
        events += self._contacts.resolve(before)
        events += self._arrivals()
        if flying.size:
            events += losses(self.world, flying)
        self._open_collectors(events)
        return events

    def _arrivals(self) -> list[Event]:
        events = []
        s = self.ships
        for i, t in list(self.trips.items()):
            if t.arrival != self.tick:
                continue
            del self.trips[i]
            if t.ring_slot >= 0:
                self.world.rest(i, ShipStatus.INSTALLED, np.zeros(2))
                events.append(Event(self.tick, "installed", i, {"slot": t.ring_slot}))
                continue
            if t.partner >= 0:
                if s.status[t.partner] != ShipStatus.DERELICT:
                    self.world.abandon(i)
                    s.status[i] = ShipStatus.IN_FLIGHT
                    continue
                self.world.rest(i, ShipStatus.PARKED, s.pos[i] - s.pos[t.partner], partner=t.partner)
                events.append(Event(self.tick, "meeting", i, {"other": t.partner}))
                continue
            name = self.bodies.bodies[t.target].name
            if t.target in self.harbors:
                self.harbors[t.target].inbound.pop(i, None)
                was_waiting = s.body[i] == t.target
                docked = t.terminal is not None
                self.world.rest(i, ShipStatus.DOCKED if docked else ShipStatus.PARKED, t.offset, t.target)
                if docked:
                    events.append(Event(self.tick, "docking", i, {"body": name, "terminal": t.terminal}))
                elif not was_waiting:
                    events.append(Event(self.tick, "arrival", i, {"body": name}))
                continue
            c, _ = self.bodies.state(float(self.tick), t.target)
            missed = np.linalg.norm(s.pos[i] - c[0] - t.offset) > MISSED
            if missed and self.go_to(i, t.target, 1.0) is not None:
                continue  # pushed off its route by a contact: a short trip to get there
            self.world.rest(i, ShipStatus.PARKED, s.pos[i] - c[0], t.target)
            events.append(Event(self.tick, "arrival", i, {"body": name}))
        return events

    def _open_collectors(self, events: list[Event]) -> None:
        s = self.ships
        i = np.flatnonzero((s.status == ShipStatus.INSTALLED) & (s.opening < 1))
        s.opening[i] = np.minimum(s.opening[i] + 1 / self.scenario.parameters.opening_ticks, 1.0)
        for ship in i[s.opening[i] > 1 - 1e-9].tolist():
            s.opening[ship] = 1.0
            events.append(Event(self.tick, "opened", ship))
        self.world.harvested += self.power()

    # --- internals --------------------------------------------------------------------

    def _plan(
        self, ship: int, target: Target, pace: float, mass: float | None, partner: int = -1,
        ring_slot: int = -1,
    ) -> Trip | None:
        s, station = self.ships, target.body if target.body in self.harbors else -1
        if s.status[ship] in (*GONE, ShipStatus.BRAKING, ShipStatus.INSTALLED):
            return None
        mass = s.mass[ship] if mass is None else mass
        max_acc = self.scenario.hulls[s.hull[ship]].thrust / mass
        p, v, tick, legs, here = s.pos[ship], s.vel[ship], self.tick, [], int(s.body[ship])
        if ship in self.trips and self.trips[ship].guided[tick - self.trips[ship].start]:
            return None  # no change of mind on a reserved lane
        resting = here >= 0 and s.status[ship] in STILL and ship not in self.trips
        if resting and here in self.harbors:
            if here == target.body:
                return None
            harbor, slot = self.harbors[here], self.harbors[here].slot_of(ship)
            if slot is not None and np.any(harbor.slots[slot[0], slot[1] + 1:] != docking.FREE):
                return None  # another ship waits behind this one
            outside = self.planner.berth_distance(here, s.radius[ship])
            out = docking.way_out(s.offset[ship], outside, GUIDED_PACE * max_acc)
            legs.append(self.planner.absolute(out, here, tick))
            if harbor.bay == ship and not self._lane_clear(ship, here, legs[0].pos):
                return None  # the lane of the bay crosses the inner circle
            p, v, tick = legs[0].pos[-1], legs[0].vel[-1], tick + legs[0].duration
        found = self.planner.plan(
            p, v, tick, target, max_acc, pace, s.radius[ship], self.scenario.boundary,
            start_body=here if resting else -1, beside=self.world.berths(here, but=ship) if resting else None,
            occupied=self.world.occupied(ship),
        )
        if found is None:
            return None
        flight, offset = found
        legs += flight
        slot = None
        if ring_slot >= 0:
            arrival = self.tick + sum(leg.duration for leg in legs)
            legs.append(self.ring.descent(ring_slot, arrival, max_acc))
        if station >= 0:
            arrival = self.tick + sum(leg.duration for leg in legs)
            column = int(np.argmin([abs(turn_between(np.arctan2(offset[1], offset[0]), a))
                                    for a in docking.COLUMNS]))
            ring = self.harbors[station].open_ring(column, arrival)
            slot = (column, ring)
            inside = docking.way_in(column, ring, float(np.linalg.norm(offset)), GUIDED_PACE * max_acc)
            legs.append(self.planner.absolute(inside, station, arrival))
            offset = docking.slot_position(column, ring)
        return self._trip(ship, legs, offset, mass, target.body, partner, slot, ring_slot=ring_slot)

    def _trip(
        self, ship: int, legs: list[Leg], offset: Vectors, mass: float, body: int,
        partner: int = -1, slot: tuple[int, int] | None = None, terminal: int | None = None,
        ring_slot: int = -1,
    ) -> Trip:
        whole = join(legs)
        guided = np.concatenate([np.full(leg.duration, leg.guided) for leg in legs] + [[legs[-1].guided]])
        rate = mass * self.scenario.parameters.energy_per_impulse
        total = float(whole.delta_v[-1])
        return Trip(
            ship, body, self.tick, total * rate, offset, whole.pos, whole.vel,
            (total - whole.delta_v) * rate, guided, partner, slot, terminal, ring_slot,
        )

    def _lane_clear(self, ship: int, station: int, pos: Vectors) -> bool:
        """Whether a ship can follow `pos`, a place for each tick from now, without meeting
        another one on the lanes of the station."""
        size = 2 * self.ships.radius[ship] + 0.1
        for other in self.trips.values():
            if other.ship == ship or not other.guided.any() or other.target != station and other.partner >= 0:
                continue
            k = np.minimum(self.tick - other.start + np.arange(len(pos)), other.duration)
            if np.linalg.norm(pos - other.pos[k], axis=1).min() < size:
                return False
        return True

    def _guided_trip(
        self, ship: int, station: int, leg: Leg, slot: tuple[int, int] | None = None,
        terminal: int | None = None,
    ) -> Trip | None:
        """Move inside the waiting area, if no other ship is on the way."""
        leg_abs = self.planner.absolute(leg, station, self.tick)
        if not self._lane_clear(ship, station, leg_abs.pos):
            return None
        trip = self._trip(ship, [leg_abs], leg.pos[-1], self.ships.mass[ship], station, -1, slot, terminal)
        harbor = self.harbors[station]
        harbor.release(ship)
        if terminal is not None:
            harbor.terminals[terminal] = ship
        else:
            harbor.slots[slot] = ship
        self.trips[ship] = trip
        return trip

    def _advance_queues(self) -> None:
        """Waiting ships move inward as places free up."""
        for station, harbor in self.harbors.items():
            for column, ring in np.argwhere(harbor.slots[:, 1:] != docking.FREE).tolist():
                ship = int(harbor.slots[column, ring + 1])
                if (harbor.slots[column, ring] == docking.FREE and ship not in self.trips
                        and self.ships.status[ship] == ShipStatus.PARKED):
                    start, end = docking.slot_position(column, ring + 1), docking.slot_position(column, ring)
                    self._guided_trip(ship, station, line(start, end, self.world.guided_limit(ship)), (column, ring))

    def _drift(self, ship: int, ticks: NDArray[np.int64]) -> tuple[Vectors, Vectors]:
        """Where a derelict will be at some ticks, all multiples of GRID."""
        if ship not in self.world.drifts or self.tick - self.world.drifts[ship][0] > MEETING_HORIZON:
            self.world.drifts[ship] = (self.tick, [self.ships.pos[ship].copy()], [self.ships.vel[ship].copy()])
        start, pos, vel = self.world.drifts[ship]
        first = GRID - start % GRID  # to the next multiple of GRID, then a sample for each
        needed = (int(ticks[-1]) - start - first) // GRID + 2
        while len(pos) < needed:
            t = start if len(pos) == 1 else start + first + (len(pos) - 2) * GRID
            p, v = advance(self.bodies, pos[-1][None], vel[-1][None], np.zeros((1, 2)), float(t),
                           float(first if len(pos) == 1 else GRID))
            pos.append(p[0])
            vel.append(v[0])
        k = (ticks - start - first) // GRID + 1
        return np.array(pos)[k], np.array(vel)[k]

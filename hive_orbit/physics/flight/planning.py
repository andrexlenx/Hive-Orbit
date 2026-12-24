"""Trips from start to end: the way out of a station, the flight, the lane where it ends.

`guidance.py` finds the flight; here it meets the rest of the world: who is where, which
places are free, how much energy the ship needs. Nothing changes until a ship leaves.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from hive_orbit.physics.places import docking
from hive_orbit.physics.places.swarm import APPROACH_HEIGHT, GATE_HEIGHT
from hive_orbit.physics.ships import ShipStatus
from hive_orbit.physics.space.geometry import apart, nearest, polar, rotate, turn_between
from hive_orbit.physics.space.integrator import advance
from hive_orbit.physics.space.orbits import Vectors
from hive_orbit.physics.world import GONE, GUIDED_PACE, STILL, World

from .guidance import GRID, Planner, Target, around
from .legs import Leg, Trip, join, line

BERTH_SPACING = 2.6  # between the centres of two ships parked side by side
MEETING_GAP = 0.4  # between two hulls that exchange energy or cargo
QUEUE_GAP = 0.1  # the same when one is behind the other on an asteroid
MEETING_HORIZON = 2000  # a ship does not chase a derelict for longer than this


class Planning:
    def __init__(self, world: World) -> None:
        self.world = world
        self.planner = Planner(world.bodies)

    def estimate_trip(self, ship: int, target: int, pace: float, mass: float | None = None) -> Trip | None:
        """See `Engine.estimate_trip`."""
        w = self.world
        if w.bodies.mu[target] > 0:
            raise ValueError("ships can only stop beside asteroids and stations")
        distance, landing = self.planner.berth_distance(target, w.ships.radius[ship]), w.landing_height(ship, target)

        def states(t: NDArray[np.int64]) -> tuple[Vectors, Vectors]:
            p, v = w.bodies.state(t.astype(float), target)
            return p[:, 0], v[:, 0]

        if target in w.harbors:
            columns = np.array([polar(1.0, a) for a in docking.COLUMNS])

            def places(side: Vectors, arrival: int) -> list[Vectors]:
                harbor = w.harbors[target]
                return [distance * columns[c] for c in np.argsort(-(columns @ side), kind="stable")
                        if harbor.open_ring(int(c), arrival) is not None]
        elif w.bodies.bodies[target].kind == "site":  # its centre, where nobody else goes
            if not w.scenario.hulls[w.ships.hull[ship]].founder:
                raise ValueError("only founders go where there is no station yet")
            return self._plan(ship, Target(states, 0.0, lambda side, arrival: [np.zeros(2)], target), pace, mass)
        else:
            taken, free = w.room(ship, target)
            if not free:
                return None

            if landing is not None:  # above the places where the ground is good
                distance = self.planner.hover_distance(target, w.ships.radius[ship])
                sites = w.ground.sites(target, landing).places
                sites = np.array([p for p in sites if apart(p, taken) >= BERTH_SPACING]).reshape(-1, 2)
                above = sites * (distance / np.linalg.norm(sites, axis=1, keepdims=True))

            def places(side: Vectors, arrival: int) -> list[Vectors]:
                angle = w.bodies.facing(float(arrival), target)[0]
                side = rotate(side, -angle)
                if landing is None:
                    found = around(side, distance, taken, BERTH_SPACING)
                else:
                    found = above[np.argsort(-(above @ side), kind="stable")]
                return [rotate(p, angle) for p in found]

        return self._plan(ship, Target(states, distance, places, target), pace, mass)

    def estimate_meeting(self, ship: int, other: int, pace: float) -> Trip | None:
        """See `Engine.estimate_meeting`."""
        w, s = self.world, self.world.ships
        if ship == other or w.helper(other) not in (-1, ship):
            return None  # somebody else is taking care of it
        if w.on_asteroid(other):
            return self._estimate_transfer(ship, other, pace)
        if s.status[other] != ShipStatus.DERELICT:
            return None
        distance = float(s.radius[ship] + s.radius[other] + MEETING_GAP)

        def places(side: Vectors, arrival: int) -> list[Vectors]:
            return around(side, distance, np.zeros((0, 2)), 0.0)

        target = Target(lambda t: self._drift(other, t), distance, places, horizon=MEETING_HORIZON)
        return self._plan(ship, target, pace, None, partner=other)

    def alongside(self, ship: int, other: int) -> Vectors:
        """Where a ship stops to trade with one on an asteroid, in the frame of the asteroid:
        behind it, or on top of it if a third ship is in the way."""
        w, s = self.world, self.world.ships
        size = s.radius[ship] + s.radius[other]
        behind = s.offset[other] - polar(size + QUEUE_GAP, s.nose[other])
        others = w.berths(int(s.body[other]), {ship, other})
        room = nearest(behind, np.array(list(others.values())).reshape(-1, 2))
        return behind if room >= size + QUEUE_GAP else s.offset[other].copy()

    def _estimate_transfer(self, ship: int, other: int, pace: float) -> Trip | None:
        w, s = self.world, self.world.ships
        body, place = int(s.body[other]), self.alongside(ship, other)
        r = float(np.linalg.norm(place))
        distance = max(self.planner.hover_distance(body, s.radius[ship]), r)

        def states(t: NDArray[np.int64]) -> tuple[Vectors, Vectors]:
            p, v = w.bodies.state(t.astype(float), body)
            return p[:, 0], v[:, 0]

        def places(side: Vectors, arrival: int) -> list[Vectors]:
            return [rotate(place * distance / r, w.bodies.facing(float(arrival), body)[0])]

        target = Target(states, distance, places, body, final=(place, float(s.nose[other])))
        return self._plan(ship, target, pace, None, partner=other)

    def estimate_slot(self, ship: int, slot: int, pace: float) -> Trip | None:
        """See `Engine.estimate_slot`."""
        w = self.world
        ring = w.ring
        if ring is None or not w.scenario.hulls[w.ships.hull[ship]].collector:
            raise ValueError("only collectors go to the Dyson ring, if there is one")
        if ring.slots[slot] not in (docking.FREE, ship):
            return None
        target = Target(
            lambda t: ring.state(slot, t, GATE_HEIGHT), 0.0, lambda side, arrival: [np.zeros(2)],
            closer=(ring.parent, ring.radius + APPROACH_HEIGHT),
        )
        return self._plan(ship, target, pace, None, ring_slot=slot)

    def assemble(
        self, ship: int, legs: list[Leg], offset: Vectors, mass: float, body: int,
        partner: int = -1, slot: tuple[int, int] | None = None, terminal: int | None = None,
        ring_slot: int = -1, nose: float | None = None,
    ) -> Trip:
        """One trip out of legs that follow each other, with the energy it takes."""
        w = self.world
        whole = join(legs)
        ticks = [leg.duration for leg in legs]
        ticks[-1] += 1  # the tables include the last moment
        guided = np.repeat([leg.guided for leg in legs], ticks)
        assisted = np.repeat([leg.assisted for leg in legs], ticks)
        rate = mass * w.scenario.parameters.energy_per_impulse
        total = float(whole.delta_v[-1])
        return Trip(
            ship, body, w.tick, total * rate, offset, whole.pos, whole.vel,
            (total - whole.delta_v) * rate, guided, assisted, partner, slot, terminal, ring_slot, nose,
        )

    def lane_clear(self, ship: int, station: int, pos: Vectors) -> bool:
        """Whether a ship can follow `pos`, a place for each tick from now, without meeting
        another one on the lanes of the station."""
        w = self.world
        size = 2 * w.ships.radius[ship] + 0.1
        for other in w.trips.values():
            if ship in (other.ship, other.partner) or not other.guided.any():
                continue
            if other.target != station and other.partner >= 0:
                continue
            k = np.minimum(w.tick - other.start + np.arange(len(pos)), other.duration)
            if np.linalg.norm(pos - other.pos[k], axis=1).min() < size:
                return False
        return True

    def _plan(
        self, ship: int, target: Target, pace: float, mass: float | None, partner: int = -1,
        ring_slot: int = -1,
    ) -> Trip | None:
        w = self.world
        s, station = w.ships, target.body if target.body in w.harbors else -1
        if s.status[ship] in (*GONE, ShipStatus.BRAKING, ShipStatus.INSTALLED):
            return None
        mass = s.mass[ship] if mass is None else mass
        max_acc = w.scenario.hulls[s.hull[ship]].thrust / mass
        p, v, tick, legs, here = s.pos[ship], s.vel[ship], w.tick, [], int(s.body[ship])
        if ship in w.trips and w.trips[ship].guided[tick - w.trips[ship].start]:
            return None  # no change of mind on a reserved lane
        resting = here >= 0 and s.status[ship] in STILL and ship not in w.trips
        if resting and here in w.harbors:
            if here == target.body:
                return None
            harbor, slot = w.harbors[here], w.harbors[here].slot_of(ship)
            if slot is not None and np.any(harbor.slots[slot[0], slot[1] + 1:] != docking.FREE):
                return None  # another ship waits behind this one
            outside = self.planner.berth_distance(here, s.radius[ship])
            place = harbor.place_of(ship)
            out = docking.way_out(s.offset[ship], place, outside, GUIDED_PACE * max_acc)
            legs.append(self.planner.absolute(out, here, tick))
            shared = ship in harbor.bays or (place is not None and harbor.level > 1)
            if shared and not self.lane_clear(ship, here, legs[0].pos):
                return None  # others may be on the inner circle, or on the same lane
        if legs:
            p, v, tick = legs[0].pos[-1], legs[0].vel[-1], tick + legs[0].duration
        beside = np.array(list(w.berths(here, w.company(ship)).values())).reshape(-1, 2) if resting else None
        climbs = [0.0]  # distances from the centre of an asteroid at which the flight can start, 0 from where it is
        if resting and here not in w.harbors:
            climbs = [self.planner.hover_distance(here, s.radius[ship]) if self._needs_lane(ship, here) else 0.0]
            if len(beside):  # if others are in the way, over them
                climbs.append(self.planner.passing_distance(here, s.radius[ship]))
        for height in climbs:
            if height > 0:
                up = s.offset[ship] * (height / np.linalg.norm(s.offset[ship]))
                climb = line(s.offset[ship], up, pace * max_acc, assisted=False)
                legs = [self.planner.absolute(climb, here, w.tick)]
                if not self.lane_clear(ship, here, legs[0].pos):
                    return None  # another one is leaving from here
                p, v, tick = legs[0].pos[-1], legs[0].vel[-1], w.tick + legs[0].duration
            found = self.planner.plan(
                p, v, tick, target, max_acc, pace, s.radius[ship], w.scenario.boundary,
                start_body=here if resting else -1, beside=beside,
                occupied=w.occupied(ship),
            )
            if found is not None:
                break
        else:
            return None
        flight, offset = found
        legs += flight
        slot, nose = None, None
        arrival = w.tick + sum(leg.duration for leg in legs)
        if ring_slot >= 0:
            legs.append(w.ring.descent(ring_slot, arrival, max_acc))
        elif station >= 0:
            column = int(np.argmin([abs(turn_between(np.arctan2(offset[1], offset[0]), a))
                                    for a in docking.COLUMNS]))
            ring = w.harbors[station].open_ring(column, arrival)
            slot = (column, ring)
            inside = docking.way_in(column, ring, float(np.linalg.norm(offset)), GUIDED_PACE * max_acc)
            legs.append(self.planner.absolute(inside, station, arrival))
            offset = docking.slot_position(column, ring)
        elif target.body >= 0:
            offset = rotate(offset, -w.bodies.facing(float(arrival), target.body)[0])
            landing, final = w.landing_height(ship, target.body), target.final
            if final is None and landing is not None:
                sites = w.ground.sites(target.body, landing)
                k = int(np.argmax(sites.places @ offset / np.linalg.norm(sites.places, axis=1)))
                final = sites.places[k], float(sites.noses[k])
            if final is not None:
                above, (offset, nose) = offset, final
                down = line(above, offset, pace * max_acc, assisted=False)
                legs.append(self.planner.absolute(down, target.body, arrival))
        return self.assemble(ship, legs, offset, mass, target.body, partner, slot, ring_slot=ring_slot, nose=nose)

    def _needs_lane(self, ship: int, body: int) -> bool:
        """Whether a ship leaves an asteroid by climbing first: from the ground, from beside
        another ship, or from anywhere so low that the asteroid would push it away."""
        w, s = self.world, self.world.ships
        low = np.linalg.norm(s.offset[ship]) < w.bodies.radius[body] + s.radius[ship]
        return bool(low or s.partner[ship] >= 0 or w.landing_height(ship, body) is not None)

    def _drift(self, ship: int, ticks: NDArray[np.int64]) -> tuple[Vectors, Vectors]:
        """Where a derelict will be at some ticks, all multiples of GRID."""
        w = self.world
        if ship not in w.drifts or w.tick - w.drifts[ship][0] > MEETING_HORIZON:
            w.drifts[ship] = (w.tick, [w.ships.pos[ship].copy()], [w.ships.vel[ship].copy()])
        start, pos, vel = w.drifts[ship]
        first = GRID - start % GRID  # to the next multiple of GRID, then a sample for each
        needed = (int(ticks[-1]) - start - first) // GRID + 2
        while len(pos) < needed:
            t = start if len(pos) == 1 else start + first + (len(pos) - 2) * GRID
            p, v = advance(w.bodies, pos[-1][None], vel[-1][None], np.zeros((1, 2)), float(t),
                           float(first if len(pos) == 1 else GRID))
            pos.append(p[0])
            vel.append(v[0])
        k = (ticks - start - first) // GRID + 1
        return np.array(pos)[k], np.array(vel)[k]

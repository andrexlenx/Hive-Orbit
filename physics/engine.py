"""The engine: holds the tick, the bodies and the ships, and advances the world."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
from numpy.typing import NDArray

from . import docking
from .bodies import BodySystem
from .docking import Harbor
from .geometry import polar, turn_between
from .guidance import GRID, Planner, Target, around
from .integrator import advance
from .legs import Leg, Trip, join, line
from .orbits import Vectors, mean_motion, relative_state
from .scenario import Scenario
from .ships import Ships, ShipStatus
from .swarm import APPROACH_HEIGHT, GATE_HEIGHT, DysonRing
from .traffic import MARGIN, SAMPLES, avoidance, separate

# How firmly a ship returns to its planned path (per tick squared, per tick). Gentle, so
# that it can move aside for the others; firm on the reserved lanes.
FREE_GAINS, GUIDED_GAINS = (0.002, 0.09), (0.04, 0.4)
BERTH_SPACING = 2.6  # between the centres of two ships parked side by side
MEETING_GAP = 0.4  # between two hulls that exchange energy or cargo
MEETING_HORIZON = 2000  # a ship does not chase a derelict for longer than this
GUIDED_PACE = 0.8
BRAKE_RESERVE = 1.15  # energy kept for the emergency brake, as a multiple of what it needs
MISSED = 1.0  # from its place: farther than this, the ship has not arrived
BUMP_SPEED = 0.05  # contacts slower than this raise no event
TURN_RATE = 0.2  # radians per tick: how fast a ship turns
GONE = (ShipStatus.LOST,)
STILL = (ShipStatus.PARKED, ShipStatus.DOCKED)
FIXED = (*STILL, ShipStatus.INSTALLED)
BAY_CLEARANCE = 1.5  # nothing nearer than this to the centre of the bay when a ship appears


@dataclass(frozen=True)
class Event:
    tick: int
    kind: str
    ship: int
    data: dict[str, Any] = field(default_factory=dict)


class Engine:
    def __init__(self, scenario: Scenario) -> None:
        self.scenario = scenario
        self.tick = 0
        self.bodies = BodySystem(scenario.bodies)
        self.planner = Planner(self.bodies)
        self.ships = Ships()
        self.trips: dict[int, Trip] = {}  # by ship
        self.harbors = {i: Harbor() for i, b in enumerate(scenario.bodies) if b.kind == "station"}
        self.ring = DysonRing(scenario.ring, self.bodies) if scenario.ring else None
        self.harvested = 0.0  # energy gathered by the collectors so far
        self._touching: set[tuple[int, int]] = set()  # contacts of the last tick: no new event for them
        self._pending: list[Event] = []  # raised between two ticks
        self._drifts: dict[int, tuple[int, list[Vectors], list[Vectors]]] = {}
        self._asteroids = np.array([i for i, b in enumerate(scenario.bodies) if b.mu == 0])
        self._ahead: dict[int, Vectors] = {}  # their positions at the next ticks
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
        self._rest(i, ShipStatus.PARKED, offset, body)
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
        self._rest(i, ShipStatus.DOCKED, place, station)
        harbor.bay = i
        self._pending.append(Event(self.tick, "built", i, {"body": self.bodies.bodies[station].name}))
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
        return max(1, round(self.bodies.radius[asteroid] * self.scenario.parameters.sites_per_radius))

    def cargo(self, ship: int) -> float:
        return float(self.ships.mass[ship] - self.scenario.hulls[self.ships.hull[ship]].empty_mass)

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
            taken = self._berths(target, but=ship)
            if len(taken) >= self.sites(target):
                return None

            def places(side: Vectors, arrival: int) -> list[Vectors]:
                return around(side, distance, taken, BERTH_SPACING)

        return self._plan(ship, Target(states, distance, places, target), pace, mass)

    def estimate_meeting(self, ship: int, other: int, pace: float) -> Trip | None:
        """Plan a trip that ends beside a derelict."""
        s = self.ships
        if s.status[other] != ShipStatus.DERELICT or ship == other:
            return None
        if self._helper(other) not in (-1, ship):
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
        self._abandon(i)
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
            return self.ships.status[trip.partner] == ShipStatus.DERELICT and self._helper(trip.partner) in (-1, trip.ship)
        taken = self._berths(trip.target, but=trip.ship)
        near = len(taken) and np.linalg.norm(taken - trip.offset, axis=1).min() < BERTH_SPACING
        return len(taken) < self.sites(trip.target) and not near

    def _helper(self, derelict: int) -> int:
        """Ship that is beside a derelict, or on its way to it. -1 if there is none."""
        found = np.flatnonzero(self.ships.partner == derelict)
        return int(found[0]) if found.size else -1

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
        leg = docking.way_to_terminal(slot[0], terminal, self._guided_limit(ship))
        return self._guided_trip(ship, station, leg, terminal=terminal)

    def exchange(self, ship: int, other: int, energy: float, cargo: float) -> bool:
        """Give energy to a derelict and take cargo from it. Part of the energy is lost on
        the way. False, and nothing happens, if the two are not side by side or lack either."""
        s = self.ships
        beside = s.status[ship] == ShipStatus.PARKED and s.partner[ship] == other
        if not beside or s.status[other] != ShipStatus.DERELICT:
            return False
        hold = self.scenario.hulls[s.hull[ship]].capacity - self.cargo(ship)
        eps = 1e-9
        if not (0 <= energy <= s.energy[ship] + eps and 0 <= cargo <= min(hold, self.cargo(other)) + eps):
            return False
        s.energy[ship] = max(s.energy[ship] - energy, 0.0)
        received = energy * self.scenario.parameters.transfer_efficiency
        s.energy[other] = min(s.energy[other] + received, s.energy_capacity[other])
        s.mass[ship] += cargo
        s.mass[other] -= cargo
        if energy > 0:
            s.status[other] = ShipStatus.IN_FLIGHT
        self._pending.append(Event(self.tick, "exchange", ship, {
            "other": other, "energy": float(energy), "cargo": float(cargo),
        }))
        return True

    # --- the update cycle -------------------------------------------------------------

    def step(self) -> list[Event]:
        """One tick: guide and integrate the ships, then contacts, arrivals and losses."""
        ships = self.ships
        events, self._pending = self._pending, []
        self._advance_queues()
        events += self._guide()
        before = ships.pos.copy()
        flying = np.flatnonzero(~np.isin(ships.status, FIXED + GONE) | self._has_trip())
        if flying.size:
            ships.pos[flying], ships.vel[flying] = advance(
                self.bodies, ships.pos[flying], ships.vel[flying], ships.thrust[flying], float(self.tick)
            )
            self._turn(flying)
        self._face_asteroids()
        self.tick += 1
        self._follow_hosts()
        events += self._contacts(before)
        events += self._arrivals()
        if flying.size:
            events += self._losses(flying)
        self._open_collectors(events)
        return events

    def _turn(self, flying: NDArray[np.int64]) -> None:
        """The nose follows the thrust, or the motion when the engines are off. Ships enter a
        terminal nose first and keep their direction on the other lanes, so they back out."""
        s = self.ships
        thrusting = np.any(s.thrust[flying] != 0, axis=1, keepdims=True)
        nose = np.where(thrusting, s.thrust[flying], s.vel[flying])
        wanted = np.arctan2(nose[:, 1], nose[:, 0])
        guided = self._guided()
        for k in np.flatnonzero(guided[flying]).tolist():
            trip = self.trips[int(flying[k])]
            wanted[k] = s.heading[flying[k]]
            if trip.ring_slot >= 0 and self.tick - trip.start > trip.duration / 2:
                wanted[k] = self.ring.angle(trip.ring_slot, self.tick) + np.pi  # panels towards the star
            if trip.terminal is not None:
                motion = trip.vel[self.tick - trip.start] - self.bodies.state(float(self.tick), trip.target)[1][0]
                if np.linalg.norm(motion) > 1e-3:
                    wanted[k] = np.arctan2(motion[1], motion[0])
        self._turn_to(flying, wanted)

    def _face_asteroids(self) -> None:
        """Ships beside an asteroid point their nose, where the drill is, at its centre."""
        s = self.ships
        beside = np.isin(s.body, self._asteroids) & ~np.isin(s.body, list(self.harbors))
        ships = np.flatnonzero(beside & (s.status == ShipStatus.PARKED) & ~self._has_trip())
        self._turn_to(ships, np.arctan2(-s.offset[ships, 1], -s.offset[ships, 0]))

    def _turn_to(self, ships: NDArray[np.int64], wanted: NDArray[np.float64]) -> None:
        turn = np.angle(np.exp(1j * (wanted - self.ships.heading[ships])))
        self.ships.heading[ships] += np.clip(turn, -TURN_RATE, TURN_RATE)

    def _has_trip(self) -> NDArray[np.bool_]:
        out = np.zeros(len(self.ships), bool)
        out[list(self.trips)] = True
        return out

    def _guided(self) -> NDArray[np.bool_]:
        """Ships on a reserved lane right now."""
        out = np.zeros(len(self.ships), bool)
        for i, t in self.trips.items():
            out[i] = t.guided[min(self.tick - t.start, t.duration)]
        return out

    def _guide(self) -> list[Event]:
        """Turn plans, avoidance and emergency brakes into thrust, and spend its energy."""
        s, p = self.ships, self.scenario.parameters
        events = self._brake_if_needed()
        braking = np.flatnonzero(s.status == ShipStatus.BRAKING)
        i = np.array([*self.trips, *braking], int)
        if i.size == 0:
            return events
        n = len(self.trips)
        guided = self._guided()
        acc = np.zeros((len(i), 2))
        if n:
            rows = [(t.pos[k], t.vel[k], t.vel[k + 1] - t.vel[k])
                    for t in self.trips.values() for k in (self.tick - t.start,)]
            pos, vel, planned = (np.array(x) for x in zip(*rows, strict=True))
            gain = np.where(guided[i[:n], None], np.array(GUIDED_GAINS), np.array(FREE_GAINS))
            acc[:n] = planned + gain[:, :1] * (pos - s.pos[i[:n]]) + gain[:, 1:] * (vel - s.vel[i[:n]])
        # gravity half a tick ahead: the thrust stays constant over the whole tick
        gravity = self.bodies.gravity(s.pos[i] + s.vel[i] / 2, self.tick + 0.5)
        thrust = acc - gravity
        if braking.size:
            wanted = self.bodies.circular_velocity(s.pos[braking], float(self.tick)) - s.vel[braking]
            thrust[n:] = wanted
        push = self._avoidance(guided)[i]
        available = self._max_acc(i)
        thrust[:n] += push[:n]

        size = np.linalg.norm(thrust, axis=1)
        cost = s.mass[i] * p.energy_per_impulse
        assisted = guided[i]  # on its lanes the station supplies the energy
        used = np.minimum(size, np.where(assisted, available, np.minimum(available, s.energy[i] / cost)))
        s.thrust[i] = thrust * (used / np.maximum(size, 1e-30))[:, None]
        s.energy[i] = np.maximum(s.energy[i] - used * cost * ~assisted, 0.0)
        for k, ship in enumerate(i.tolist()):
            stopped = k >= n and size[k] <= 1e-3 * self.scenario.world_scale
            if stopped or (s.energy[ship] <= 0 and not assisted[k]):
                self._abandon(ship)
                s.status[ship] = ShipStatus.DERELICT
                events.append(Event(self.tick, "derelict", ship))
        return events

    def _brake_if_needed(self) -> list[Event]:
        """A ship that will not make it stops in orbit while it still can: a derelict that
        stays put can be found and recovered."""
        s = self.ships
        short = [i for i, t in self.trips.items()
                 if s.energy[i] < t.energy_left[self.tick - t.start]
                 and not t.guided[self.tick - t.start] and s.body[i] < 0]
        if not short:
            return []
        i = np.array(short)
        dv = np.linalg.norm(self.bodies.circular_velocity(s.pos[i], float(self.tick)) - s.vel[i], axis=1)
        # while braking, the ship keeps moving and the velocity to reach keeps turning
        margin = 2 * self._max_acc(i)
        needed = (BRAKE_RESERVE * dv + margin) * s.mass[i] * self.scenario.parameters.energy_per_impulse
        events = []
        for ship in i[s.energy[i] <= needed].tolist():
            self._abandon(ship)
            s.status[ship] = ShipStatus.BRAKING
            events.append(Event(self.tick, "braking", ship))
        return events

    def _avoidance(self, guided: NDArray[np.bool_]) -> Vectors:
        """Push of each ship away from the ones it would pass too close to."""
        s = self.ships
        here = np.flatnonzero(~np.isin(s.status, (ShipStatus.LOST, ShipStatus.INSTALLED)))
        future = s.pos + s.vel * SAMPLES[:, None, None]
        for i, t in self.trips.items():
            k = self.tick - t.start
            rows = np.minimum(k + SAMPLES, t.duration)
            late = (k + SAMPLES - rows)[:, None]
            future[:, i] = t.pos[rows] + late * t.vel[-1] + (s.pos[i] - t.pos[k])
        yields = self._has_trip() & ~guided
        index = np.full(len(s) + 1, -1)
        index[here] = np.arange(len(here))
        # asteroids and stations count too, or a ship could be pushed against one: they do
        # not move aside, and their size leaves alone the ships that follow their plan
        a = self._asteroids
        rocks = np.stack([self._asteroid_positions(self.tick + int(k)) for k in SAMPLES])
        size = self.bodies.keep_out_radius[a] - MARGIN - 0.1
        push = np.zeros((len(s), 2))
        push[here] = avoidance(
            np.concatenate([future[:, here], rocks], axis=1),
            np.concatenate([yields[here], np.zeros(len(a), bool)]),
            np.concatenate([s.radius[here], size]),
            np.concatenate([index[s.partner[here]], np.full(len(a), -1)]),
        )[: len(here)]
        return push

    def _asteroid_positions(self, tick: int) -> Vectors:
        """Every tick needs the same few moments of the ones before it, plus one."""
        if tick not in self._ahead:
            for old in [k for k in self._ahead if k < self.tick]:
                del self._ahead[old]
            self._ahead[tick] = self.bodies.state(float(tick), self._asteroids)[0]
        return self._ahead[tick]

    def _follow_hosts(self) -> None:
        """Ships at rest move with the body, or the ship, that they are beside."""
        s = self.ships
        rest = np.isin(s.status, STILL) & ~self._has_trip()
        at_body = np.flatnonzero(rest & (s.body >= 0))
        if at_body.size:
            c, vc = self.bodies.state(float(self.tick), s.body[at_body])
            s.pos[at_body], s.vel[at_body] = c + s.offset[at_body], vc
        installed = np.flatnonzero(s.status == ShipStatus.INSTALLED)
        if installed.size:
            held = {int(ship): k for k, ship in enumerate(self.ring.slots) if ship != docking.FREE}
            slots, t = np.array([held[i] for i in installed.tolist()]), float(self.tick)
            s.pos[installed], s.vel[installed] = self.ring.state(slots, np.full(len(slots), t))
            s.heading[installed] = self.ring.angle(slots, t) + np.pi  # panels towards the star
        beside = np.flatnonzero(rest & (s.body < 0))
        for i in beside.tolist():
            k = int(s.partner[i])
            if s.status[k] == ShipStatus.DERELICT:
                s.pos[i], s.vel[i] = s.pos[k] + s.offset[i], s.vel[k]
            else:  # the other one has left
                s.status[i], s.partner[i] = ShipStatus.IN_FLIGHT, -1

    def _contacts(self, before: Vectors) -> list[Event]:
        s = self.ships
        events, now = [], set()  # bodies are listed by index, ships as -1 - index
        here = np.flatnonzero(s.status != ShipStatus.LOST)
        guided = self._guided()
        free = ~np.isin(s.status, FIXED) | (self._has_trip() & ~guided)
        index = np.full(len(s) + 1, -1)
        index[here] = np.arange(len(here))
        pos, vel = s.pos[here], s.vel[here]
        touched = separate(before[here], pos, vel, s.mass[here], s.radius[here],
                           (free & ~guided)[here], index[s.partner[here]])
        s.pos[here], s.vel[here] = pos, vel
        for c in touched:
            a, b = int(here[c.a]), int(here[c.b])
            self._drifts.pop(a, None), self._drifts.pop(b, None)
            now.add((a, -1 - b))
            if c.speed > BUMP_SPEED and (a, -1 - b) not in self._touching:
                events.append(Event(self.tick, "contact", a, {"other": b, "speed": c.speed}))
        events += self._ground_contacts(np.flatnonzero(free & ~guided & (s.status != ShipStatus.LOST)), now)
        self._touching = now
        return events

    def _ground_contacts(self, ships: NDArray[np.int64], now: set[tuple[int, int]]) -> list[Event]:
        """Asteroids and stations push away the ships that touch them."""
        s, a = self.ships, self._asteroids
        if ships.size == 0 or a.size == 0:
            return []
        c, vc = self.bodies.state(float(self.tick), a)
        d = s.pos[ships][:, None] - c[None]
        r = np.linalg.norm(d, axis=-1)
        size = self.bodies.radius[a] + s.radius[ships][:, None]
        events = []
        for k, b in np.argwhere(r < size).tolist():
            i, n = int(ships[k]), d[k, b] / max(r[k, b], 1e-9)
            speed = -float((s.vel[i] - vc[b]) @ n)
            s.pos[i] = c[b] + n * size[k, b]
            s.vel[i] += max(speed, 0.0) * n
            self._drifts.pop(i, None)
            now.add((i, int(a[b])))
            if speed > BUMP_SPEED and (i, int(a[b])) not in self._touching:
                name = self.bodies.bodies[a[b]].name
                events.append(Event(self.tick, "contact", i, {"body": name, "speed": speed}))
        return events

    def _arrivals(self) -> list[Event]:
        events = []
        s = self.ships
        for i, t in list(self.trips.items()):
            if t.arrival != self.tick:
                continue
            del self.trips[i]
            if t.ring_slot >= 0:
                self._rest(i, ShipStatus.INSTALLED, np.zeros(2))
                events.append(Event(self.tick, "installed", i, {"slot": t.ring_slot}))
                continue
            if t.partner >= 0:
                if s.status[t.partner] != ShipStatus.DERELICT:
                    self._abandon(i)
                    s.status[i] = ShipStatus.IN_FLIGHT
                    continue
                self._rest(i, ShipStatus.PARKED, s.pos[i] - s.pos[t.partner], partner=t.partner)
                events.append(Event(self.tick, "meeting", i, {"other": t.partner}))
                continue
            name = self.bodies.bodies[t.target].name
            if t.target in self.harbors:
                self.harbors[t.target].inbound.pop(i, None)
                was_waiting = s.body[i] == t.target
                docked = t.terminal is not None
                self._rest(i, ShipStatus.DOCKED if docked else ShipStatus.PARKED, t.offset, t.target)
                if docked:
                    events.append(Event(self.tick, "docking", i, {"body": name, "terminal": t.terminal}))
                elif not was_waiting:
                    events.append(Event(self.tick, "arrival", i, {"body": name}))
                continue
            c, _ = self.bodies.state(float(self.tick), t.target)
            missed = np.linalg.norm(s.pos[i] - c[0] - t.offset) > MISSED
            if missed and self.go_to(i, t.target, 1.0) is not None:
                continue  # pushed off its route by a contact: a short trip to get there
            self._rest(i, ShipStatus.PARKED, s.pos[i] - c[0], t.target)
            events.append(Event(self.tick, "arrival", i, {"body": name}))
        return events

    def _losses(self, flying: np.ndarray) -> list[Event]:
        """Ships that fell onto a body with mass or crossed the boundary."""
        ships, a = self.ships, self.bodies.attractors
        events = []
        centres, _ = self.bodies.state(float(self.tick), a)
        d = np.linalg.norm(ships.pos[flying][:, None] - centres[None], axis=-1)
        hit = d < self.bodies.radius[a]
        outside = np.linalg.norm(ships.pos[flying], axis=1) > self.scenario.boundary
        for k in np.flatnonzero(hit.any(axis=1) | outside):
            i = int(flying[k])
            self._abandon(i)
            ships.status[i] = ShipStatus.LOST
            if hit[k].any():
                body = self.bodies.bodies[a[hit[k].argmax()]].name
                events.append(Event(self.tick, "impact", i, {"body": body}))
            else:
                events.append(Event(self.tick, "left_world", i))
        return events

    def _open_collectors(self, events: list[Event]) -> None:
        s = self.ships
        i = np.flatnonzero((s.status == ShipStatus.INSTALLED) & (s.opening < 1))
        s.opening[i] = np.minimum(s.opening[i] + 1 / self.scenario.parameters.opening_ticks, 1.0)
        for ship in i[s.opening[i] > 1 - 1e-9].tolist():
            s.opening[ship] = 1.0
            events.append(Event(self.tick, "opened", ship))
        self.harvested += self.power()

    # --- internals --------------------------------------------------------------------

    def _max_acc(self, ships: NDArray[np.int64]) -> NDArray[np.float64]:
        thrust = np.array([self.scenario.hulls[self.ships.hull[i]].thrust for i in ships])
        return thrust / self.ships.mass[ships]

    def _guided_limit(self, ship: int) -> float:
        return GUIDED_PACE * float(self._max_acc(np.array([ship]))[0])

    def _abandon(self, ship: int) -> None:
        """Forget the trip and free every place held."""
        self.trips.pop(ship, None)
        self.ships.thrust[ship] = 0.0
        self.ships.body[ship] = self.ships.partner[ship] = -1
        self._drifts.pop(ship, None)
        for harbor in self.harbors.values():
            harbor.release(ship)
        if self.ring is not None:
            self.ring.release(ship)

    def _rest(self, ship: int, status: ShipStatus, offset: Vectors, body: int = -1, partner: int = -1) -> None:
        s = self.ships
        s.thrust[ship] = 0.0
        s.status[ship], s.body[ship], s.partner[ship], s.offset[ship] = status, body, partner, offset

    def _occupied(self, but: int) -> list[int]:
        """Asteroids with a ship beside them, or on its way there."""
        s = self.ships
        found = {int(b) for i, b in enumerate(s.body) if b >= 0 and i != but}
        found |= {t.target for i, t in self.trips.items() if t.target >= 0 and i != but}
        return sorted(found - self.harbors.keys())

    def _berths(self, body: int, but: int) -> Vectors:
        """Places beside a body that ships occupy or are heading for."""
        s = self.ships
        held = [s.offset[i] for i in np.flatnonzero((s.body == body) & (s.status == ShipStatus.PARKED))
                if i != but and i not in self.trips]
        held += [t.offset for i, t in self.trips.items() if t.target == body and i != but]
        return np.array(held).reshape(-1, 2)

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
            start_body=here if resting else -1, beside=self._berths(here, but=ship) if resting else None,
            occupied=self._occupied(ship),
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
                    self._guided_trip(ship, station, line(start, end, self._guided_limit(ship)), (column, ring))

    def _drift(self, ship: int, ticks: NDArray[np.int64]) -> tuple[Vectors, Vectors]:
        """Where a derelict will be at some ticks, all multiples of GRID."""
        if ship not in self._drifts or self.tick - self._drifts[ship][0] > MEETING_HORIZON:
            self._drifts[ship] = (self.tick, [self.ships.pos[ship].copy()], [self.ships.vel[ship].copy()])
        start, pos, vel = self._drifts[ship]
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

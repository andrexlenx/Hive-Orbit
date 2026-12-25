"""The engine: what agents can read and ask, and the cycle that advances the world.

The work is done elsewhere: `planning.py` estimates trips, `orders.py` carries out what
agents ask, and at each tick `control.py`, `motion.py`, `contacts.py` and `arrivals.py` move
the ships. They all share the `World`.
"""

from __future__ import annotations

import numpy as np

from hive_orbit.physics.flight import motion
from hive_orbit.physics.flight.arrivals import arrivals
from hive_orbit.physics.flight.contacts import Contacts, losses
from hive_orbit.physics.flight.control import Control
from hive_orbit.physics.flight.legs import Trip
from hive_orbit.physics.flight.planning import Planning
from hive_orbit.physics.places import founding
from hive_orbit.physics.space.integrator import advance
from hive_orbit.physics.space.orbits import mean_motion, relative_state

from .orders import Orders
from .scenario import Orbit, Scenario
from .ships import ShipStatus
from .world import FIXED, GONE, Event, World


class Engine:
    def __init__(self, scenario: Scenario) -> None:
        self.world = w = World(scenario)
        # the same objects as in the world, for those who use the engine
        self.scenario, self.bodies, self.ships = w.scenario, w.bodies, w.ships
        self.trips, self.harbors, self.ring = w.trips, w.harbors, w.ring
        self._planning = Planning(w)
        self._orders = Orders(w, self._planning)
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
        return self._orders.add_ship(hull, pos, vel)

    def add_parked_ship(self, hull: str, body: int, angle: float | None = None) -> int:
        """Add a ship beside a body. At a station it takes the first free waiting slot; at an
        asteroid it stops in the direction `angle` from the one of the star, on the ground if
        it can land."""
        return self._orders.add_parked_ship(hull, body, angle)

    def build(self, station: int, hull: str, energy: float | None = None, bay: int = 0) -> int | None:
        """A new ship appears in a construction bay, docked, with a full battery or with
        `energy`. None if the bay is not empty."""
        return self._orders.build(station, hull, energy, bay)

    # --- adding stations --------------------------------------------------------------

    def find_place(self) -> Orbit | None:
        """An orbit where one more station would be in nobody's way. None if there is none."""
        return founding.find_place(self.world)

    def upgrade(self, station: int) -> bool:
        """A station goes to the next level, with more terminals and bays: see `docking.LEVELS`. False, and
        nothing happens, while somebody is in one of them, or if there is no other level."""
        return self._orders.upgrade(station)

    def add_site(self, name: str, orbit: Orbit) -> int:
        """Keep a place for a station that is not there yet. Routes avoid it from now on."""
        return self._orders.add_site(name, orbit)

    def open_site(self, ship: int) -> int | None:
        """A founder at rest in its site becomes a station. None, and nothing happens, if it is not there."""
        return self._orders.open_site(ship)

    # --- what agents can read ---------------------------------------------------------

    def neighbors(self, ship: int, radius: float) -> list[int]:
        """Other ships within `radius`, nearest first."""
        d = np.linalg.norm(self.ships.pos - self.ships.pos[ship], axis=1)
        order = np.argsort(d, kind="stable")
        gone = np.isin(self.ships.status, GONE)
        return [int(i) for i in order if i != ship and d[i] <= radius and not gone[i]]

    def sites(self, asteroid: int) -> int:
        """How many ships can land on an asteroid at the same time. The others do not count."""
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
        return self._planning.estimate_trip(ship, target, pace, mass)

    def estimate_meeting(self, ship: int, other: int, pace: float) -> Trip | None:
        """Plan a trip that ends beside another ship: a derelict, or one at rest on an asteroid.
        There it stops behind the other one, or on top of it, without taking a mining site."""
        return self._planning.estimate_meeting(ship, other, pace)

    def estimate_slot(self, ship: int, slot: int, pace: float) -> Trip | None:
        """Plan the trip of a collector to a slot of the Dyson ring. None if it is held."""
        return self._planning.estimate_slot(ship, slot, pace)

    def power(self) -> float:
        """Energy that the collectors gather in a tick."""
        return float(self.yields()[1].sum()) * self.scenario.parameters.collector_power

    def yields(self) -> tuple[np.ndarray, np.ndarray]:
        """The collectors in the ring, and the share of `collector_power` that each one gathers. It is
        larger with neighbours in the slots beside its own."""
        if self.ring is None:
            return np.zeros(0, np.int64), np.zeros(0)
        s, p, slots = self.ships, self.scenario.parameters, self.ring.slots
        installed = np.zeros(len(slots), bool)
        held = slots >= 0  # some by collectors that are still on their way
        installed[held] = s.status[slots[held]] == ShipStatus.INSTALLED
        share = p.isolated_yield + (1 - p.isolated_yield) / 2 * self.ring.neighbors(installed)
        return slots[installed], s.opening[slots[installed]] * share[installed]

    # --- what agents can ask ----------------------------------------------------------

    def go_to(self, ship: int, target: int, pace: float) -> Trip | None:
        """Leave for a body: the same as estimating the trip and starting it."""
        return self.start(self.estimate_trip(ship, target, pace))

    def meet(self, ship: int, other: int, pace: float) -> Trip | None:
        """Leave for a derelict, or for a ship on an asteroid, and stop beside it."""
        return self.start(self.estimate_meeting(ship, other, pace))

    def go_to_slot(self, ship: int, slot: int, pace: float) -> Trip | None:
        """Leave for a slot of the Dyson ring."""
        return self.start(self.estimate_slot(ship, slot, pace))

    def start(self, trip: Trip | None) -> Trip | None:
        """Leave with an estimate made in this same tick. The place at the arrival is reserved
        from now on. None if the estimate is old or another ship took the place meanwhile."""
        return self._orders.start(trip)

    def dock(self, ship: int, terminal: int) -> Trip | None:
        """Move from the first ring of the waiting area into a terminal. None if the terminal
        is held or the way is not clear yet."""
        return self._orders.dock(ship, terminal)

    def exchange(self, ship: int, other: int, energy: float, cargo: float) -> bool:
        """Give energy to the ship met and take cargo from it, or hand it over if `cargo` is
        negative. Part of the energy is lost on the way. False, and nothing happens, if the two are not side by side or lack either."""
        return self._orders.exchange(ship, other, energy, cargo)

    def dig(self, ship: int, cargo: float, energy: float) -> bool:
        """Put cargo in the hold of a ship on the ground of an asteroid, for some energy. False,
        and nothing happens, if it is not there, lacks the energy or has no room."""
        return self._orders.dig(ship, cargo, energy)

    def unload(self, ship: int, cargo: float) -> bool:
        """Take cargo from a docked ship. False, and nothing happens, if it has less."""
        return self._orders.unload(ship, cargo)

    def recharge(self, ship: int, energy: float) -> bool:
        """Give energy to a docked ship. False, and nothing happens, if it does not fit."""
        return self._orders.recharge(ship, energy)

    # --- the update cycle -------------------------------------------------------------

    def step(self) -> list[Event]:
        """One tick: guide and integrate the ships, then contacts, arrivals and losses."""
        w, ships = self.world, self.ships
        events, w.pending = w.pending, []
        self._orders.advance_queues()
        events += self._control.guide()
        before = ships.pos.copy()
        flying = np.flatnonzero(~np.isin(ships.status, FIXED + GONE) | w.has_trip())
        if flying.size:
            ships.pos[flying], ships.vel[flying] = advance(
                self.bodies, ships.pos[flying], ships.vel[flying], ships.thrust[flying], float(w.tick)
            )
            motion.turn(w, flying)
        motion.face_asteroids(w)
        w.tick += 1
        motion.follow_hosts(w)
        events += self._contacts.resolve(before)
        events += arrivals(w, self._planning, self._orders)
        if flying.size:
            events += losses(w, flying)
        events += self._open_collectors()
        motion.move_gear(w)
        w.harvested += self.power()
        return events

    def _open_collectors(self) -> list[Event]:
        s = self.ships
        i = np.flatnonzero((s.status == ShipStatus.INSTALLED) & (s.opening < 1))
        s.opening[i] = np.minimum(s.opening[i] + 1 / self.scenario.parameters.opening_ticks, 1.0)
        opened = i[s.opening[i] > 1 - 1e-9]
        s.opening[opened] = 1.0
        return [Event(self.tick, "opened", ship) for ship in opened.tolist()]

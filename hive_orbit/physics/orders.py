"""What ships are told to do: appear, leave, dock, trade. Places are granted here.

A place goes to the first ship that asks and is held from the moment it leaves.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from hive_orbit.physics.flight.legs import Leg, Trip, line
from hive_orbit.physics.flight.planning import BERTH_SPACING, Planning
from hive_orbit.physics.places import docking, founding
from hive_orbit.physics.space.geometry import apart, polar

from .scenario import Orbit
from .ships import ShipStatus
from .world import APART, Event, World

EPS = 1e-9  # rounding allowed in the amounts exchanged
BAY_CLEARANCE = 1.35  # nothing nearer than this to the centre of a bay when a ship appears: less than between two bays


class Orders:
    def __init__(self, world: World, planning: Planning) -> None:
        self.world = world
        self.planning = planning

    def add_ship(self, hull: str, pos: np.ndarray, vel: np.ndarray) -> int:
        w = self.world
        h = w.scenario.hulls[hull]
        return w.ships.add(
            hull, np.asarray(pos, float), np.asarray(vel, float), h.empty_mass, h.radius, h.energy_capacity
        )

    def add_parked_ship(self, hull: str, body: int, angle: float | None = None) -> int:
        """See `Engine.add_parked_ship`."""
        w = self.world
        slot, nose = None, None
        landing = self.world.scenario.hulls[hull].landing_height if w.bodies.bodies[body].kind == "asteroid" else None
        if body in w.harbors:
            free = np.argwhere(w.harbors[body].slots.T == docking.FREE)
            if len(free) == 0:
                raise ValueError("the waiting area is full")
            slot = (int(free[0][1]), int(free[0][0]))
            offset = docking.slot_position(*slot)
        elif landing is not None:
            sites = w.ground.sites(body, landing)
            k = int(np.argmax(sites.places @ polar(1.0, angle or 0.0) / np.linalg.norm(sites.places, axis=1)))
            offset, nose = sites.places[k], float(sites.noses[k])
        else:
            r = self.planning.planner.berth_distance(body, w.scenario.hulls[hull].radius)
            offset = polar(r, angle or 0.0)
        i = self.add_ship(hull, *w.bodies.attached(offset, float(w.tick), body))
        if slot:
            w.harbors[body].slots[slot] = i
        w.rest(i, ShipStatus.PARKED, offset, body, nose=nose)
        return i

    def build(self, station: int, hull: str, energy: float | None = None, bay: int = 0) -> int | None:
        """See `Engine.build`."""
        w, harbor = self.world, self.world.harbors[station]
        place, lane = harbor.places.bays[bay].at, harbor.places.bays[bay].lane
        c, vc = w.bodies.state(float(w.tick), station)
        near = np.linalg.norm(w.ships.pos - c[0] - place, axis=1) < BAY_CLEARANCE
        if harbor.bays[bay] != docking.FREE or near.any():
            return None
        i = self.add_ship(hull, c[0] + place, vc[0])
        w.ships.heading[i] = lane
        if energy is not None:
            w.ships.energy[i] = min(energy, w.ships.energy_capacity[i])
        w.rest(i, ShipStatus.DOCKED, place, station)
        harbor.bays[bay] = i
        w.pending.append(Event(w.tick, "built", i, {"body": w.bodies.bodies[station].name}))
        return i

    def upgrade(self, station: int) -> bool:
        """See `Engine.upgrade`."""
        w, harbor = self.world, self.world.harbors[station]
        if not harbor.quiet or harbor.level == len(docking.LEVELS):
            return False
        harbor.reshape(harbor.level + 1)
        w.pending.append(Event(w.tick, "upgraded", -1, {"body": w.bodies.bodies[station].name, "level": harbor.level}))
        return True

    def add_site(self, name: str, orbit: Orbit) -> int:
        """See `Engine.add_site`."""
        w = self.world
        like = next(b for b in w.bodies.bodies if b.kind == "station")
        star = w.bodies.bodies[founding.star(w)].name
        site = w.add_site(replace(like, name=name, kind="site", parent=star, orbit=orbit))
        self.planning.planner.refresh()
        return site

    def open_site(self, ship: int) -> int | None:
        """See `Engine.open_site`."""
        w, site = self.world, int(self.world.ships.body[ship])
        if site < 0 or w.bodies.bodies[site].kind != "site" or ship in w.trips:
            return None
        w.abandon(ship)
        w.ships.status[ship] = ShipStatus.FOUNDED
        w.open_site(site)
        w.pending.append(Event(w.tick, "founded", ship, {"body": w.bodies.bodies[site].name}))
        return site

    def start(self, trip: Trip | None) -> Trip | None:
        """See `Engine.start`."""
        w = self.world
        if trip is None or trip.start != w.tick or not self._still_free(trip):
            return None
        s, i = w.ships, trip.ship
        self._warn_visitor(i)
        w.abandon(i)
        s.status[i] = ShipStatus.IN_FLIGHT
        s.partner[i] = trip.partner
        if trip.slot is not None:
            harbor = w.harbors[trip.target]
            harbor.slots[trip.slot] = i
            harbor.inbound[i] = trip.arrival
        if trip.ring_slot >= 0:
            w.ring.slots[trip.ring_slot] = i
        w.trips[i] = trip
        return trip

    def _warn_visitor(self, ship: int) -> None:
        """A ship on its way to one that leaves an asteroid is told at once. Its trip goes on, so
        that it can choose what to do."""
        w, visitor = self.world, self.world.helper(ship)
        if visitor not in w.trips or not w.on_asteroid(ship):
            return
        if np.linalg.norm(w.ships.pos[visitor] - w.ships.pos[ship]) > APART:
            w.ships.partner[visitor] = -1
        w.pending.append(Event(w.tick, "partner_left", visitor, {"other": ship}))

    def dock(self, ship: int, terminal: int) -> Trip | None:
        """See `Engine.dock`."""
        w = self.world
        s, station = w.ships, int(w.ships.body[ship])
        harbor = w.harbors.get(station)
        slot = harbor.slot_of(ship) if harbor else None
        if slot is None or slot[1] != 0 or s.status[ship] != ShipStatus.PARKED or ship in w.trips:
            return None
        if harbor.terminals[terminal] != docking.FREE:
            return None
        leg = docking.way_to_terminal(slot[0], harbor.places.terminals[terminal], w.guided_limit(ship))
        return self._guided_trip(ship, station, leg, terminal=terminal)

    def exchange(self, ship: int, other: int, energy: float, cargo: float) -> bool:
        """See `Engine.exchange`."""
        w, s = self.world, self.world.ships
        derelict = s.status[other] == ShipStatus.DERELICT
        beside = s.status[ship] == ShipStatus.PARKED and s.partner[ship] == other and ship not in w.trips
        if not beside or not (derelict or w.on_asteroid(other)):
            return False
        most = min(w.hold(ship), w.cargo(other)) if cargo > 0 else min(w.hold(other), w.cargo(ship))
        if not (0 <= energy <= s.energy[ship] + EPS and abs(cargo) <= most + EPS):
            return False
        s.energy[ship] = max(s.energy[ship] - energy, 0.0)
        received = energy * w.scenario.parameters.transfer_efficiency
        s.energy[other] = min(s.energy[other] + received, s.energy_capacity[other])
        s.mass[ship] += cargo
        s.mass[other] -= cargo
        if derelict and energy > 0:
            s.status[other] = ShipStatus.IN_FLIGHT
        w.pending.append(Event(w.tick, "exchange" if derelict else "transfer", ship, {
            "other": other, "energy": float(energy), "cargo": float(cargo),
        }))
        return True

    def dig(self, ship: int, cargo: float, energy: float) -> bool:
        """See `Engine.dig`."""
        w, s = self.world, self.world.ships
        landed = w.on_asteroid(ship) and w.landing_height(ship, int(s.body[ship])) is not None
        if not landed or not (0 <= cargo <= w.hold(ship) + EPS and 0 <= energy <= s.energy[ship] + EPS):
            return False
        s.mass[ship] += cargo
        s.energy[ship] = max(s.energy[ship] - energy, 0.0)
        return True

    def unload(self, ship: int, cargo: float) -> bool:
        """See `Engine.unload`."""
        w, s = self.world, self.world.ships
        if s.status[ship] != ShipStatus.DOCKED or not 0 <= cargo <= w.cargo(ship) + EPS:
            return False
        s.mass[ship] -= cargo
        return True

    def recharge(self, ship: int, energy: float) -> bool:
        """See `Engine.recharge`."""
        s = self.world.ships
        if s.status[ship] != ShipStatus.DOCKED or not 0 <= energy <= s.energy_capacity[ship] - s.energy[ship] + EPS:
            return False
        s.energy[ship] = min(s.energy[ship] + energy, s.energy_capacity[ship])
        return True

    def advance_queues(self) -> None:
        """Waiting ships move inward as places free up."""
        w = self.world
        for station, harbor in w.harbors.items():
            for column, ring in np.argwhere(harbor.slots[:, 1:] != docking.FREE).tolist():
                ship = int(harbor.slots[column, ring + 1])
                if (harbor.slots[column, ring] == docking.FREE and ship not in w.trips
                        and w.ships.status[ship] == ShipStatus.PARKED):
                    start, end = docking.slot_position(column, ring + 1), docking.slot_position(column, ring)
                    self._guided_trip(ship, station, line(start, end, w.guided_limit(ship)), (column, ring))

    def _still_free(self, trip: Trip) -> bool:
        w = self.world
        if trip.slot is not None:
            return w.harbors[trip.target].open_ring(trip.slot[0], trip.arrival) == trip.slot[1]
        if trip.ring_slot >= 0:
            return w.ring.slots[trip.ring_slot] in (docking.FREE, trip.ship)
        if trip.partner >= 0:
            if w.helper(trip.partner) not in (-1, trip.ship):
                return False
            if trip.target < 0:
                return w.ships.status[trip.partner] == ShipStatus.DERELICT
            return w.on_asteroid(trip.partner) and np.allclose(
                self.planning.alongside(trip.ship, trip.partner), trip.offset)
        taken, free = w.room(trip.ship, trip.target)
        return free and apart(trip.offset, taken) >= BERTH_SPACING

    def _guided_trip(
        self, ship: int, station: int, leg: Leg, slot: tuple[int, int] | None = None,
        terminal: int | None = None,
    ) -> Trip | None:
        """Move inside the waiting area, if no other ship is on the way."""
        w = self.world
        leg_abs = self.planning.planner.absolute(leg, station, w.tick)
        if not self.planning.lane_clear(ship, station, leg_abs.pos):
            return None
        trip = self.planning.assemble(ship, [leg_abs], leg.pos[-1], w.ships.mass[ship], station, -1, slot, terminal)
        harbor = w.harbors[station]
        harbor.release(ship)
        if terminal is not None:
            harbor.terminals[terminal] = ship
        else:
            harbor.slots[slot] = ship
        w.trips[ship] = trip
        return trip

"""What happens when a trip ends."""

from __future__ import annotations

import numpy as np

from hive_orbit.physics.orders import Orders
from hive_orbit.physics.ships import ShipStatus
from hive_orbit.physics.space.geometry import rotate
from hive_orbit.physics.world import Event, World

from .planning import Planning

MISSED = 1.0  # from its place: farther than this, the ship has not arrived


def arrivals(world: World, planning: Planning, orders: Orders) -> list[Event]:
    """Ships whose trip ends at this tick stop where it ends."""
    events = []
    s = world.ships
    for i, t in list(world.trips.items()):
        if t.arrival != world.tick:
            continue
        del world.trips[i]
        if t.ring_slot >= 0:
            world.rest(i, ShipStatus.INSTALLED, np.zeros(2))
            events.append(Event(world.tick, "installed", i, {"slot": t.ring_slot}))
            continue
        if t.partner >= 0 and t.target < 0:
            if s.status[t.partner] != ShipStatus.DERELICT:
                world.abandon(i)
                s.status[i] = ShipStatus.IN_FLIGHT
                continue
            world.rest(i, ShipStatus.PARKED, s.pos[i] - s.pos[t.partner], partner=t.partner)
            events.append(Event(world.tick, "meeting", i, {"other": t.partner}))
            continue
        name = world.bodies.bodies[t.target].name
        if t.target in world.harbors:
            world.harbors[t.target].inbound.pop(i, None)
            was_waiting = s.body[i] == t.target
            docked = t.terminal is not None
            world.rest(i, ShipStatus.DOCKED if docked else ShipStatus.PARKED, t.offset, t.target)
            if docked:
                events.append(Event(world.tick, "docking", i, {"body": name, "terminal": t.terminal}))
            elif not was_waiting:
                events.append(Event(world.tick, "arrival", i, {"body": name}))
            continue
        c, _ = world.bodies.state(float(world.tick), t.target)
        offset = rotate(s.pos[i] - c[0], -world.bodies.facing(float(world.tick), t.target)[0])
        missed = np.linalg.norm(offset - t.offset) > MISSED
        there = t.partner >= 0 and s.partner[i] == t.partner and world.on_asteroid(t.partner)
        if missed:  # pushed off its route by a contact: a short trip to get there
            again = planning.estimate_meeting(i, t.partner, 1.0) if there else planning.estimate_trip(i, t.target, 1.0)
            if orders.start(again) is not None:
                continue
        world.rest(i, ShipStatus.PARKED, offset, t.target, t.partner if there else -1, nose=t.nose)
        if there:
            events.append(Event(world.tick, "meeting", i, {"other": t.partner}))
            continue
        events.append(Event(world.tick, "arrival", i, {"body": name}))
    return events

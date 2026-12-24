"""Where ships point, and how the ones at rest move with what they are beside."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from hive_orbit.physics.places import docking
from hive_orbit.physics.ships import ShipStatus
from hive_orbit.physics.world import APART, STILL, World

TURN_RATE = 0.2  # radians per tick: how fast a ship turns
LEGS_OUT = 0.5  # opening of a miner with its legs out and its drill still under the hull


def turn(world: World, flying: NDArray[np.int64]) -> None:
    """The nose follows the thrust, or the motion when the engines are off. Ships enter a
    terminal nose first and keep their direction on the other lanes, so they back out."""
    s = world.ships
    thrusting = np.any(s.thrust[flying] != 0, axis=1, keepdims=True)
    nose = np.where(thrusting, s.thrust[flying], s.vel[flying])
    wanted = np.arctan2(nose[:, 1], nose[:, 0])
    guided = world.guided()
    for k in np.flatnonzero(guided[flying]).tolist():
        trip = world.trips[int(flying[k])]
        wanted[k] = s.heading[flying[k]]
        if trip.ring_slot >= 0 and world.tick - trip.start > trip.duration / 2:
            wanted[k] = world.ring.angle(trip.ring_slot, world.tick) + np.pi  # panels towards the star
        if trip.nose is not None and world.tick - trip.start > trip.duration / 2:  # legs first
            wanted[k] = trip.nose + world.bodies.facing(float(world.tick), trip.target)[0]
        if trip.terminal is not None:
            motion = trip.vel[world.tick - trip.start] - world.bodies.state(float(world.tick), trip.target)[1][0]
            if np.linalg.norm(motion) > 1e-3:
                wanted[k] = np.arctan2(motion[1], motion[0])
    _turn_to(world, flying, wanted)


def face_asteroids(world: World) -> None:
    """Ships beside an asteroid point their nose, where the drill is, at its centre, or at the
    ground if they landed."""
    s = world.ships
    beside = np.isin(s.body, world.asteroids) & ~np.isin(s.body, list(world.harbors))
    ships = np.flatnonzero(beside & (s.status == ShipStatus.PARKED) & ~world.has_trip())
    if ships.size:
        _turn_to(world, ships, s.nose[ships] + world.bodies.facing(float(world.tick), s.body[ships])[0])


def move_gear(world: World) -> None:
    """Miners put out their legs to come down on an asteroid and the drill once they are there.
    They leave with the drill inside, and fold the legs once they are off the ground."""
    s, step = world.ships, 1 / world.scenario.parameters.gear_ticks
    for i, hull in enumerate(s.hull):
        if world.scenario.hulls[hull].landing_height is None:
            continue
        trip, wanted = world.trips.get(i), 0.0
        if trip is not None:
            k = world.tick - trip.start
            if trip.guided[k] and not trip.assisted[k]:
                wanted = LEGS_OUT
        elif world.on_asteroid(i) and s.partner[i] < 0:
            wanted = 1.0
        s.opening[i] += np.clip(wanted - s.opening[i], -step, step)


def follow_hosts(world: World) -> None:
    """Ships at rest move with the body, or the ship, that they are beside."""
    s = world.ships
    rest = np.isin(s.status, STILL) & ~world.has_trip()
    at_body = np.flatnonzero(rest & (s.body >= 0))
    if at_body.size:
        s.pos[at_body], s.vel[at_body] = world.bodies.attached(
            s.offset[at_body], float(world.tick), s.body[at_body])
    for i in np.flatnonzero(rest & (s.body >= 0) & (s.partner >= 0)).tolist():
        k = int(s.partner[i])
        if not world.on_asteroid(k) and np.linalg.norm(s.pos[i] - s.pos[k]) > APART:
            s.partner[i] = -1  # the other one has left, and until here they could overlap
    installed = np.flatnonzero(s.status == ShipStatus.INSTALLED)
    if installed.size:
        held = {int(ship): k for k, ship in enumerate(world.ring.slots) if ship != docking.FREE}
        slots, t = np.array([held[i] for i in installed.tolist()]), float(world.tick)
        s.pos[installed], s.vel[installed] = world.ring.state(slots, np.full(len(slots), t))
        s.heading[installed] = world.ring.angle(slots, t) + np.pi  # panels towards the star
    beside = np.flatnonzero(rest & (s.body < 0))
    for i in beside.tolist():
        k = int(s.partner[i])
        if s.status[k] == ShipStatus.DERELICT:
            s.pos[i], s.vel[i] = s.pos[k] + s.offset[i], s.vel[k]
        else:  # the other one has left
            s.status[i], s.partner[i] = ShipStatus.IN_FLIGHT, -1


def _turn_to(world: World, ships: NDArray[np.int64], wanted: NDArray[np.float64]) -> None:
    turn = np.angle(np.exp(1j * (wanted - world.ships.heading[ships])))
    world.ships.heading[ships] += np.clip(turn, -TURN_RATE, TURN_RATE)

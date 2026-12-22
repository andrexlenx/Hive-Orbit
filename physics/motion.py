"""Where ships point, and how the ones at rest move with what they are beside."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from . import docking
from .ships import ShipStatus
from .world import STILL, World

TURN_RATE = 0.2  # radians per tick: how fast a ship turns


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
        if trip.terminal is not None:
            motion = trip.vel[world.tick - trip.start] - world.bodies.state(float(world.tick), trip.target)[1][0]
            if np.linalg.norm(motion) > 1e-3:
                wanted[k] = np.arctan2(motion[1], motion[0])
    _turn_to(world, flying, wanted)


def face_asteroids(world: World) -> None:
    """Ships beside an asteroid point their nose, where the drill is, at its centre."""
    s = world.ships
    beside = np.isin(s.body, world.asteroids) & ~np.isin(s.body, list(world.harbors))
    ships = np.flatnonzero(beside & (s.status == ShipStatus.PARKED) & ~world.has_trip())
    _turn_to(world, ships, np.arctan2(-s.offset[ships, 1], -s.offset[ships, 0]))


def follow_hosts(world: World) -> None:
    """Ships at rest move with the body, or the ship, that they are beside."""
    s = world.ships
    rest = np.isin(s.status, STILL) & ~world.has_trip()
    at_body = np.flatnonzero(rest & (s.body >= 0))
    if at_body.size:
        c, vc = world.bodies.state(float(world.tick), s.body[at_body])
        s.pos[at_body], s.vel[at_body] = c + s.offset[at_body], vc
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

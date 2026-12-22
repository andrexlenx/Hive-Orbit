"""What the engines of the ships do at each tick: follow the plan, move aside, brake."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from .orbits import Vectors
from .ships import ShipStatus
from .traffic import MARGIN, SAMPLES, avoidance
from .world import Event, World

# How firmly a ship returns to its planned path (per tick squared, per tick). Gentle, so
# that it can move aside for the others; firm on the reserved lanes.
FREE_GAINS, GUIDED_GAINS = (0.002, 0.09), (0.04, 0.4)
BRAKE_RESERVE = 1.15  # energy kept for the emergency brake, as a multiple of what it needs


class Control:
    def __init__(self, world: World) -> None:
        self.world = world
        self._ahead: dict[int, Vectors] = {}  # positions of the asteroids at the next ticks

    def guide(self) -> list[Event]:
        """Turn plans, avoidance and emergency brakes into thrust, and spend its energy."""
        w = self.world
        s, p = w.ships, w.scenario.parameters
        events = self._brake_if_needed()
        braking = np.flatnonzero(s.status == ShipStatus.BRAKING)
        i = np.array([*w.trips, *braking], int)
        if i.size == 0:
            return events
        n = len(w.trips)
        guided = w.guided()
        acc = np.zeros((len(i), 2))
        if n:
            rows = [(t.pos[k], t.vel[k], t.vel[k + 1] - t.vel[k])
                    for t in w.trips.values() for k in (w.tick - t.start,)]
            pos, vel, planned = (np.array(x) for x in zip(*rows, strict=True))
            gain = np.where(guided[i[:n], None], np.array(GUIDED_GAINS), np.array(FREE_GAINS))
            acc[:n] = planned + gain[:, :1] * (pos - s.pos[i[:n]]) + gain[:, 1:] * (vel - s.vel[i[:n]])
        # gravity half a tick ahead: the thrust stays constant over the whole tick
        gravity = w.bodies.gravity(s.pos[i] + s.vel[i] / 2, w.tick + 0.5)
        thrust = acc - gravity
        if braking.size:
            wanted = w.bodies.circular_velocity(s.pos[braking], float(w.tick)) - s.vel[braking]
            thrust[n:] = wanted
        push = self._avoidance(guided)[i]
        available = w.max_acc(i)
        thrust[:n] += push[:n]

        size = np.linalg.norm(thrust, axis=1)
        cost = s.mass[i] * p.energy_per_impulse
        on_lane, assisted = guided[i], w.assisted()[i]
        # a ship never stops halfway on a lane: with an empty battery it ends the move all the same
        used = np.minimum(size, np.where(on_lane, available, np.minimum(available, s.energy[i] / cost)))
        s.thrust[i] = thrust * (used / np.maximum(size, 1e-30))[:, None]
        s.energy[i] = np.maximum(s.energy[i] - used * cost * ~assisted, 0.0)
        for k, ship in enumerate(i.tolist()):
            stopped = k >= n and size[k] <= 1e-3 * w.scenario.world_scale
            if stopped or (s.energy[ship] <= 0 and not on_lane[k]):
                w.abandon(ship)
                s.status[ship] = ShipStatus.DERELICT
                events.append(Event(w.tick, "derelict", ship))
        return events

    def _brake_if_needed(self) -> list[Event]:
        """A ship that will not make it stops in orbit while it still can: a derelict that
        stays put can be found and recovered."""
        w, s = self.world, self.world.ships
        short = [i for i, t in w.trips.items()
                 if s.energy[i] < t.energy_left[w.tick - t.start]
                 and not t.guided[w.tick - t.start] and s.body[i] < 0]
        if not short:
            return []
        i = np.array(short)
        dv = np.linalg.norm(w.bodies.circular_velocity(s.pos[i], float(w.tick)) - s.vel[i], axis=1)
        # while braking, the ship keeps moving and the velocity to reach keeps turning
        margin = 2 * w.max_acc(i)
        needed = (BRAKE_RESERVE * dv + margin) * s.mass[i] * w.scenario.parameters.energy_per_impulse
        events = []
        for ship in i[s.energy[i] <= needed].tolist():
            w.abandon(ship)
            s.status[ship] = ShipStatus.BRAKING
            events.append(Event(w.tick, "braking", ship))
        return events

    def _avoidance(self, guided: NDArray[np.bool_]) -> Vectors:
        """Push of each ship away from the ones it would pass too close to."""
        w, s = self.world, self.world.ships
        here = np.flatnonzero(~np.isin(s.status, (ShipStatus.LOST, ShipStatus.INSTALLED)))
        future = s.pos + s.vel * SAMPLES[:, None, None]
        for i, t in w.trips.items():
            k = w.tick - t.start
            rows = np.minimum(k + SAMPLES, t.duration)
            late = (k + SAMPLES - rows)[:, None]
            future[:, i] = t.pos[rows] + late * t.vel[-1] + (s.pos[i] - t.pos[k])
        yields = w.has_trip() & ~guided
        index = np.full(len(s) + 1, -1)
        index[here] = np.arange(len(here))
        # asteroids and stations count too, or a ship could be pushed against one: they do
        # not move aside, and their size leaves alone the ships that follow their plan
        a = w.asteroids
        rocks = np.stack([self._asteroid_positions(w.tick + int(k)) for k in SAMPLES])
        size = w.bodies.keep_out_radius[a] - MARGIN - 0.1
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
        w = self.world
        if tick not in self._ahead:
            for old in [k for k in self._ahead if k < w.tick]:
                del self._ahead[old]
            self._ahead[tick] = w.bodies.state(float(tick), w.asteroids)[0]
        return self._ahead[tick]

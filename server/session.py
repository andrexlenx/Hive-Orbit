"""A running simulation and the messages that describe it. Knows nothing about networking.

Messages carry codes, never sentences: the browser turns them into text in the
user's language (web/src/i18n).
"""

from __future__ import annotations

from typing import Any

import numpy as np

from physics import Engine, Trip, load_scenario
from physics.scenario import WorldScaleTooSmall, list_scenarios

from .demo import Shuttle

PROTOCOL_VERSION = 7
SPEEDS = (1, 5, 20, 50)  # ticks per snapshot
WORLD_SCALE_RANGE = (0.5, 100.0)
SHIP_FIELDS = ("id", "x", "y", "vx", "vy", "heading", "status", "energy", "load", "body", "opening", "partner")
ROUTE_POINTS = 48


class InvalidCommand(ValueError):
    """`code` is one of the keys of `errors` in web/src/i18n."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class Session:
    def __init__(self, scenario: str = "base", seed: int = 1, world_scale: float | None = None) -> None:
        self.paused = False
        self.speed = 1
        self._start(scenario, seed, world_scale)

    def _start(self, scenario: str, seed: int, world_scale: float | None) -> None:
        self.engine = Engine(load_scenario(scenario, np.random.default_rng(seed), world_scale))
        self.pilot = Shuttle(self.engine, seed)
        self.seed = seed

    def hello(self) -> list[dict[str, Any]]:
        """What a client needs to draw the world from scratch."""
        return [self.init(), self.snapshot(), *(self.route(t) for t in self.engine.trips.values())]

    def init(self) -> dict[str, Any]:
        """Everything that does not change: the client derives body positions from here."""
        e, s = self.engine, self.engine.scenario
        bodies = []
        for i, b in enumerate(e.bodies.bodies):
            o = b.orbit
            tilt, mirror = e.world.ground.turn(i) if b.kind == "asteroid" else (0.0, 1)
            bodies.append({
                "name": b.name, "kind": b.kind, "radius": b.radius,
                "keepOutRadius": float(e.bodies.keep_out_radius[i]),
                "parent": int(e.bodies.parent[i]),
                "color": b.data.get("color"),
                "spectralClass": b.data.get("spectral_class"),
                "shapeSeed": b.data.get("shape_seed"), "tilt": tilt, "mirror": mirror,
                "orbit": None if o is None else {
                    "a": o.a, "e": o.e, "omega": o.omega, "m0": o.m0,
                    "n": float(e.bodies.mean_motion[i]),
                },
            })
        ring = None
        if s.ring:
            ring = {"parent": e.ring.parent, "radius": s.ring.radius, "slotCount": s.ring.slot_count,
                    "n": e.ring.rate}
        return {
            "type": "init", "protocol": PROTOCOL_VERSION, "scenario": s.id,
            "scenarios": list_scenarios(), "speeds": SPEEDS, "seed": self.seed,
            "worldScale": s.world_scale, "minWorldScale": s.min_world_scale,
            "boundary": s.boundary, "bodies": bodies, "ring": ring,
            "ships": [self.ship(i) for i in range(len(e.ships))],
            "shipFields": SHIP_FIELDS,
        }

    def ship(self, i: int) -> dict[str, Any]:
        """What does not change about a ship. Ships built later come in a `ship` message."""
        s = self.engine.ships
        return {"id": i, "hull": s.hull[i], "radius": float(s.radius[i])}

    def snapshot(self) -> dict[str, Any]:
        s, hulls = self.engine.ships, self.engine.scenario.hulls
        rows = []
        for i in range(len(s)):
            hull = hulls[s.hull[i]]
            energy = s.energy[i] / s.energy_capacity[i]
            load = (s.mass[i] - hull.empty_mass) / hull.capacity if hull.capacity else 0.0
            rows.append([
                i, *(round(float(x), 5) for x in (*s.pos[i], *s.vel[i], s.heading[i])), int(s.status[i]),
                round(float(energy), 4), round(float(load), 4), int(s.body[i]),
                round(float(s.opening[i]), 3), int(s.partner[i]),
            ])
        return {"type": "snapshot", "tick": self.engine.tick, "paused": self.paused,
                "speed": self.speed, "ships": rows,
                "harvested": round(self.engine.harvested, 3), "power": round(self.engine.power(), 5)}

    def route(self, trip: Trip) -> dict[str, Any]:
        """The planned path of a ship, as [tick, x, y] points."""
        k = np.unique(np.linspace(0, trip.duration, ROUTE_POINTS).round().astype(int))
        points = [[trip.start + int(j), *(round(float(x), 3) for x in trip.pos[j])] for j in k]
        return {"type": "route", "ship": trip.ship, "target": trip.target, "partner": trip.partner,
                "ringSlot": trip.ring_slot, "arrival": trip.arrival, "points": points}

    def advance(self) -> list[dict[str, Any]]:
        """Advance by `speed` ticks. Produces no messages while paused."""
        if self.paused:
            return []
        messages: list[dict[str, Any]] = []
        for _ in range(self.speed):
            messages += [self.route(t) for t in self.pilot.step()]
            events = self.engine.step()
            messages += [{"type": "ship", **self.ship(e.ship)} for e in events if e.kind == "built"]
            messages += [
                {"type": "event", "tick": e.tick, "kind": e.kind, "ship": e.ship, "data": e.data}
                for e in events
            ]
            messages += [self.route(t) for t in self.pilot.handle(events)]
        return [*messages, self.snapshot()]

    def command(self, d: Any) -> list[dict[str, Any]]:
        """Run a command from the browser and return the messages for all clients."""
        if not isinstance(d, dict):
            raise InvalidCommand("invalid_command")
        match d.get("command"):
            case "pause" if isinstance(d.get("value"), bool):
                self.paused = d["value"]
            case "speed" if d.get("value") in SPEEDS:
                self.speed = int(d["value"])
            case "restart":
                self._restart(d)
                return self.hello()
            case _:
                raise InvalidCommand("invalid_command")
        return [self.snapshot()]

    def _restart(self, d: dict[str, Any]) -> None:
        """Omitted options keep their value; a new scenario starts at its own world scale."""
        current = self.engine.scenario
        scenario, seed = d.get("scenario", current.id), d.get("seed", self.seed)
        scale = d.get("worldScale", current.world_scale if scenario == current.id else None)
        if scenario not in list_scenarios():
            raise InvalidCommand("unknown_scenario")
        if type(seed) is not int or not 0 <= seed < 2**32:
            raise InvalidCommand("invalid_seed")
        low, high = WORLD_SCALE_RANGE
        if scale is not None and (type(scale) not in (int, float) or not low <= scale <= high):
            raise InvalidCommand("invalid_world_scale")
        try:
            self._start(scenario, seed, scale)
        except WorldScaleTooSmall as error:
            raise InvalidCommand("invalid_world_scale") from error

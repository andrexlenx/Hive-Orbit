"""A running simulation and the messages that describe it. Knows nothing about networking.

Messages carry codes, never sentences: the browser turns them into text in the
user's language (web/src/i18n).
"""

from __future__ import annotations

from typing import Any

import numpy as np

from physics import Engine, load_scenario
from physics.orbits import mean_motion
from physics.scenario import list_scenarios

PROTOCOL_VERSION = 2
SPEEDS = (1, 5, 20, 50)  # ticks per snapshot
WORLD_SCALE_RANGE = (0.5, 100.0)
SHIP_FIELDS = ("id", "x", "y", "vx", "vy", "heading", "status")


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
        self.seed = seed

    def init(self) -> dict[str, Any]:
        """Everything that does not change: the client derives body positions from here."""
        e, s = self.engine, self.engine.scenario
        bodies = []
        for i, b in enumerate(e.bodies.bodies):
            o = b.orbit
            bodies.append({
                "name": b.name, "kind": b.kind, "radius": b.radius,
                "keepOutRadius": float(e.bodies.keep_out_radius[i]),
                "parent": int(e.bodies.parent[i]),
                "color": b.data.get("color"),
                "spectralClass": b.data.get("spectral_class"),
                "shapeSeed": b.data.get("shape_seed"),
                "orbit": None if o is None else {
                    "a": o.a, "e": o.e, "omega": o.omega, "m0": o.m0,
                    "n": float(e.bodies.mean_motion[i]),
                },
            })
        ring = None
        if s.ring:
            p = e.bodies.index[s.ring.parent]
            ring = {"parent": p, "radius": s.ring.radius, "slotCount": s.ring.slot_count,
                    "n": float(mean_motion(e.bodies.mu[p], s.ring.radius))}
        return {
            "type": "init", "protocol": PROTOCOL_VERSION, "scenario": s.id,
            "scenarios": list_scenarios(), "speeds": SPEEDS, "seed": self.seed,
            "worldScale": s.world_scale, "boundary": s.boundary, "bodies": bodies, "ring": ring,
            "ships": [{"id": i, "hull": h, "radius": float(e.ships.radius[i])}
                      for i, h in enumerate(e.ships.hull)],
            "shipFields": SHIP_FIELDS,
        }

    def snapshot(self) -> dict[str, Any]:
        s = self.engine.ships
        rows = [
            [i, *(round(float(x), 5) for x in (*s.pos[i], *s.vel[i], s.heading[i])), int(s.status[i])]
            for i in range(len(s))
        ]
        return {"type": "snapshot", "tick": self.engine.tick, "paused": self.paused,
                "speed": self.speed, "ships": rows}

    def advance(self) -> list[dict[str, Any]]:
        """Advance by `speed` ticks. Produces no messages while paused."""
        if self.paused:
            return []
        events = [e for _ in range(self.speed) for e in self.engine.step()]
        messages: list[dict[str, Any]] = [
            {"type": "event", "tick": e.tick, "kind": e.kind, "ship": e.ship, "data": e.data}
            for e in events
        ]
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
                return [self.init(), self.snapshot()]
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
        self._start(scenario, seed, scale)

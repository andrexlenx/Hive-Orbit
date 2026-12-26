"""A running simulation and the messages that describe it. Knows nothing about networking.

Messages carry codes, never sentences: the browser turns them into text in the
user's language (web/src/i18n).
"""

from __future__ import annotations

from bisect import bisect_left
from typing import Any

import numpy as np

from hive_orbit.agents.messages.acl import Message
from hive_orbit.agents.ships.founder import Founder
from hive_orbit.agents.stations.station import Station
from hive_orbit.physics import Event, Trip
from hive_orbit.settings import describe, load_settings
from hive_orbit.simulation import HiveOrbit

from .setup import Setup, default_setup

PROTOCOL_VERSION = 16
SPEEDS = (0.5, 1, 5, 20, 50)  # ticks per snapshot: below 1, some snapshots are skipped
SHIP_FIELDS = ("id", "x", "y", "vx", "vy", "heading", "status", "energy", "load", "body", "opening", "partner",
               "state")
ROUTE_POINTS = 48
# Of the statistics, one row at a time: these, then the columns of each station
HISTORY = ("tick", "power", "harvested", "miners", "haulers", "collectors", "mined_metal", "mined_silicate",
           "delivered_metal", "delivered_silicate")
STATION_HISTORY = ("waited", "energy", "metal", "silicate", "miners", "haulers", "collectors")


class InvalidCommand(ValueError):
    """`code` is one of the keys of `errors` in web/src/i18n."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class Session:
    def __init__(self, setup: Setup | None = None, fault_rate: float = 0.0, *, model: HiveOrbit | None = None,
                 installed: dict[int, int] | None = None) -> None:
        """A new simulation or, with a `model` that comes from a file, one that goes on."""
        self.setup = setup or default_setup()
        self.paused = False
        self.speed: float = 1
        self._due = 0.0  # part of a tick already waited for
        self.model = model or self._start(self.setup, fault_rate)
        self.engine = self.model.engine
        self.installed = installed or {}  # tick at which each collector has reached its slot
        self._ring = self.ring()  # the last one sent
        self._bodies = self._shapes()  # that the clients know
        self._sent = self._measures()  # rows of the statistics that the clients have

    @staticmethod
    def _start(s: Setup, fault_rate: float) -> HiveOrbit:
        settings = load_settings(s.world, {"ships.fault_rate": fault_rate, **s.settings})
        return HiveOrbit(s.world, s.seed, s.world_scale, settings, s.stations, s.ships, s.slots, s.stock)

    def hello(self) -> list[dict[str, Any]]:
        """What a client needs to draw the world from scratch."""
        return [self.init(), self.snapshot(), self.ring(), self.stats(0), *(self.route(t) for t in self.engine.trips.values()),
                *(self.beacon(a) for a in self.model.environment.beacons),
                *(self.mark(a) for a in self.model.environment.marks)]

    def init(self) -> dict[str, Any]:
        """What a client needs once: it derives the positions of the bodies from here. New ships
        and new bodies come later in messages of their own."""
        e, s = self.engine, self.engine.scenario
        ring = None
        if s.ring:
            ring = {"parent": e.ring.parent, "radius": s.ring.radius, "slotCount": s.ring.slot_count,
                    "n": e.ring.rate}
        return {
            "type": "init", "protocol": PROTOCOL_VERSION, "setup": self.setup.to_dict(), "speeds": SPEEDS,
            "boundary": s.boundary, "bodies": [self.body(i) for i in range(len(e.bodies))], "ring": ring,
            "ships": [self.ship(i) for i in range(len(e.ships))],
            "shipFields": SHIP_FIELDS,
        }

    def body(self, i: int) -> dict[str, Any]:
        e = self.engine
        b = e.bodies.bodies[i]
        o = b.orbit
        tilt, mirror = e.world.ground.turn(i) if b.kind == "asteroid" else (0.0, 1)
        return {
            "name": b.name, "kind": b.kind, "radius": b.radius, "level": self._level(i),
            "keepOutRadius": float(e.bodies.keep_out_radius[i]),
            "parent": int(e.bodies.parent[i]),
            "color": b.data.get("color"),
            "spectralClass": b.data.get("spectral_class"),
            "shapeSeed": b.data.get("shape_seed"), "tilt": tilt, "mirror": mirror,
            "orbit": None if o is None else {
                "a": o.a, "e": o.e, "omega": o.omega, "m0": o.m0,
                "n": float(e.bodies.mean_motion[i]),
            },
        }

    def new_bodies(self) -> list[dict[str, Any]]:
        """Bodies that the clients do not know yet, or that have changed kind or level."""
        shapes = self._shapes()
        changed = [i for i, shape in enumerate(shapes) if i >= len(self._bodies) or shape != self._bodies[i]]
        self._bodies = shapes
        return [{"type": "body", "id": i, "body": self.body(i)} for i in changed]

    def _shapes(self) -> list[tuple[str, int | None]]:
        return [(b.kind, self._level(i)) for i, b in enumerate(self.engine.bodies.bodies)]

    def _level(self, i: int) -> int | None:
        """Of a station, from 1."""
        return self.engine.harbors[i].level if i in self.engine.harbors else None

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
            agent = self.model.ships.get(i)
            opening = agent.opened if isinstance(agent, Founder) else float(s.opening[i])
            rows.append([
                i, *(round(float(x), 5) for x in (*s.pos[i], *s.vel[i], s.heading[i])), int(s.status[i]),
                round(float(energy), 4), round(float(load), 4), int(s.body[i]),
                round(opening, 3), int(s.partner[i]),
                agent.state.value if agent else None,
            ])
        return {"type": "snapshot", "tick": self.engine.tick, "paused": self.paused,
                "speed": self.speed, "ships": rows,
                "harvested": round(self.engine.harvested, 3), "power": round(self.engine.power(), 5),
                "stations": [self.station(s) for s in self.model.stations.values()]}

    def station(self, s: Station) -> dict[str, Any]:
        (metal, silicate), production = s.warehouse.stock, s.production
        return {"body": s.body, "metal": round(float(metal), 3), "silicate": round(float(silicate), 3),
                "energy": round(s.warehouse.energy, 3), "goal": production.goal,
                "works": [[w.what, round(production.progress(w), 3)] for w in production.works.values()],
                "refit": round(s.upgrading.progress, 3) if s.upgrading.closed else None}

    def ring(self) -> dict[str, Any]:
        """Who holds each slot, as [collector, station that built it, tick of arrival or -1], and
        the arcs that the stations have agreed on, as [station, first slot, slots]."""
        builders = self.model.environment.builders
        slots = [None if ship < 0 else [ship, builders.get(ship, -1), self.installed.get(ship, -1)]
                 for ship in self.engine.ring.slots.tolist()] if self.engine.ring else []
        arcs = [[s.body, s.arcs.arc.first, s.arcs.arc.slots] for s in self.model.stations.values() if s.arcs.agreed]
        return {"type": "ring", "slots": slots, "arcs": arcs}

    def stats(self, first: int) -> dict[str, Any]:
        """The statistics from a row on: HISTORY, then STATION_HISTORY for each station."""
        whole, of_station = self.model.metrics.model_vars, self.model.metrics.tables["stations"]
        measured = of_station["tick"]  # as many times as there were stations

        def rows_at(tick: int) -> range:
            return range(bisect_left(measured, tick), bisect_left(measured, tick + 1))

        rows = [
            [*(round(whole[k][i], 4) for k in HISTORY),
             [[round(of_station[k][j], 3) for k in STATION_HISTORY] for j in rows_at(whole["tick"][i])]]
            for i in range(first, self._measures())
        ]
        return {"type": "stats", "first": first, "rows": rows}

    def report(self) -> dict[str, Any]:
        """All that has been measured since the start, for the file with the statistics."""
        m, ships = self.model, self.engine.ships
        now, initial = describe(m.settings), describe(load_settings(self.setup.world))
        return {
            "protocol": PROTOCOL_VERSION, "tick": self.engine.tick, "setup": self.setup.to_dict(),
            "slots": self.engine.scenario.ring.slot_count if self.engine.scenario.ring else 0,
            "measures": m.metrics.model_vars, "stations": m.metrics.tables["stations"],
            "messages": {str(p): n for p, n in m.network.sent.items()}, "undelivered": m.network.lost,
            "events": dict(m.happened),
            "news": [{"type": "event", "tick": e.tick, "kind": e.kind, "ship": e.ship, "data": e.data} for e in m.news],
            "hulls": {e.ship: ships.hull[e.ship] for e in m.news if e.ship >= 0},
            "parameters": [{**p, "initial": q["value"]} for p, q in zip(now, initial, strict=True)],
        }

    def _measures(self) -> int:
        return len(self.model.metrics.model_vars["tick"])

    def message(self, m: Message, tick: int) -> dict[str, Any]:
        """A message between two agents, with the names of the FIPA standard."""
        return {"type": "message", "tick": tick, "message": m.to_dict()}

    def beacon(self, asteroid: int) -> dict[str, Any]:
        """What the beacon of an asteroid says."""
        site = self.model.environment.beacons[asteroid]
        return {"type": "beacon", "body": asteroid, "grade": round(site.grade, 3),
                "remaining": round(site.remaining, 3), "waiting": round(site.waiting, 3), "tick": site.tick}

    def mark(self, asteroid: int) -> dict[str, Any]:
        """That a hauler was waiting at an asteroid, and when."""
        return {"type": "mark", "body": asteroid, "tick": self.model.environment.marks[asteroid]}

    def route(self, trip: Trip) -> dict[str, Any]:
        """The planned path of a ship, as [tick, x, y] points."""
        k = np.unique(np.linspace(0, trip.duration, ROUTE_POINTS).round().astype(int))
        points = [[trip.start + int(j), *(round(float(x), 3) for x in trip.pos[j])] for j in k]
        return {"type": "route", "ship": trip.ship, "target": trip.target, "partner": trip.partner,
                "ringSlot": trip.ring_slot, "arrival": trip.arrival, "points": points}

    def advance(self) -> list[dict[str, Any]]:
        """Advance by `speed` ticks. Produces no messages while paused, or while a tick is not due yet."""
        if self.paused:
            return []
        self._due += self.speed
        ticks = int(self._due)
        self._due -= ticks
        if ticks == 0:
            return []
        messages: list[dict[str, Any]] = []
        for _ in range(ticks):
            tick = self.engine.tick
            self.model.step()
            events = self.model.events
            self._follow_collectors(events)
            messages += self.new_bodies()
            messages += [{"type": "ship", **self.ship(e.ship)} for e in events if e.kind == "built"]
            messages += [
                {"type": "event", "tick": e.tick, "kind": e.kind, "ship": e.ship, "data": e.data}
                for e in events
            ]
            # after the events, which put an end to the previous trip of a ship
            messages += [self.route(t) for t in self.engine.trips.values() if t.start == tick]
            messages += [self.beacon(a) for a in sorted(self.model.environment.updated)]
            messages += [self.mark(a) for a in sorted(self.model.environment.marked)]
            messages += [self.message(m, tick) for m in self.model.delivered]
        ring = self.ring()
        if ring != self._ring:
            self._ring = ring
            messages.append(ring)
        if self._measures() > self._sent:
            messages.append(self.stats(self._sent))
            self._sent = self._measures()
        return [*messages, self.snapshot()]

    def _follow_collectors(self, events: list[Event]) -> None:
        for e in events:
            if e.kind == "installed":
                self.installed[e.ship] = e.tick

    def command(self, d: Any) -> list[dict[str, Any]]:
        """Run a command from the browser and return the messages for all clients."""
        if not isinstance(d, dict):
            raise InvalidCommand("invalid_command")
        match d.get("command"):
            case "pause" if isinstance(d.get("value"), bool):
                self.paused = d["value"]
            case "speed" if d.get("value") in SPEEDS:
                self.speed, self._due = SPEEDS[SPEEDS.index(d["value"])], 0.0
            case _:
                raise InvalidCommand("invalid_command")
        return [self.snapshot()]

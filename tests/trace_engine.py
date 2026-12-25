"""Fingerprint of the simulation: python -m tests.trace_engine

Each line sums up a whole simulation: state of the ships, trips and events at every tick and,
when there are agents, what they say, what the stations own and what they are saving for.
A refactoring must leave all of them as they were, down to the last bit. Compare the
output of two commits on the same machine: elsewhere the last decimals may differ.
"""

import hashlib
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

import numpy as np

from hive_orbit.physics import Engine, Event, load_scenario
from hive_orbit.physics.ships import ShipStatus
from hive_orbit.settings import load_settings
from hive_orbit.simulation import HiveOrbit

SHIP_ARRAYS = ("pos", "vel", "heading", "mass", "radius", "thrust", "status", "energy",
               "energy_capacity", "body", "partner", "offset", "nose", "opening")
KINDS = {"arrival", "braking", "built", "contact with a body", "contact with a ship", "derelict", "docking",
         "exchange", "founded", "impact", "installed", "left_world", "meeting", "opened",
         "partner_left", "transfer", "upgraded"}


class Trace:
    def __init__(self, engine: Engine, advance: Callable[[], list[Event]] | None = None) -> None:
        self.engine, self.hash, self.kinds = engine, hashlib.sha256(), Counter()
        self.advance = advance or engine.step

    def step(self) -> list:
        e = self.engine
        self._trips()
        events = self.advance()
        for x in events:
            self.add(x.tick, x.kind, x.ship, sorted(x.data.items()))
            of = (" with a ship" if "other" in x.data else " with a body") if x.kind == "contact" else ""
            self.kinds[x.kind + of] += 1
        for name in SHIP_ARRAYS:
            self.hash.update(getattr(e.ships, name).tobytes())
        self._trips()
        self.add(e.tick, e.harvested, e.power())
        for harbor in e.harbors.values():
            self.add(harbor.slots.tolist(), harbor.terminals.tolist(), *harbor.bays.tolist(), harbor.inbound)
        if e.ring is not None:
            self.add(e.ring.slots.tolist())
        return events

    def add(self, *values: object) -> None:
        self.hash.update(repr(values).encode())

    def _trips(self) -> None:
        for t in self.engine.trips.values():
            self.add(t.ship, t.target, t.start, t.duration, t.energy, t.partner, t.slot, t.terminal, t.ring_slot,
                     t.offset.tolist(), t.pos[-1].tolist(), t.pos[t.duration // 2].tolist(), int(t.guided.sum()))


def follow(model: HiveOrbit, ticks: int) -> Trace:
    trace = Trace(model.engine, lambda: (model.step(), model.events)[1])
    for _ in range(ticks):
        trace.step()
        trace.add([m.to_dict() for m in model.delivered])
        for s in model.stations.values():
            trace.add(s.warehouse.stock.tolist(), s.warehouse.energy, s.production.goal, len(s.terminals.queue))
    return trace


def agents(name: str, seed: int) -> Trace:
    """The world as the server runs it, with some faults, so that there are ships to recover."""
    return follow(HiveOrbit(name, seed, settings=load_settings(name, {"ships.fault_rate": 0.001})), 3000)


def stations(name: str, seed: int) -> Trace:
    """Two rich stations that share the ring. The first one starts by founding a third."""
    stock = {"metal": 30.0, "silicate": 60.0, "energy": 200.0}  # of each one
    model = HiveOrbit(name, seed, stations=2, stock=stock)
    next(iter(model.stations.values())).production.goal = "founder"
    return follow(model, 3500)


def levels(name: str, seed: int) -> Trace:
    """A rich station at level 2 that starts by reaching level 3, while the ships come and go."""
    stock = {"metal": 60.0, "silicate": 120.0, "energy": 400.0}
    model = HiveOrbit(name, seed, stock=stock)
    station, = model.stations.values()
    model.engine.upgrade(station.body)
    station.production.goal = "upgrade"
    return follow(model, 2500)


def accidents(name: str, seed: int) -> Trace:
    """Traffic between the asteroids, crossed by ships thrown at everything there is."""
    scenario, rng = load_scenario(name, np.random.default_rng(seed)), np.random.default_rng(seed)
    e = Engine(replace(scenario, ships=()))
    trace = Trace(e)
    kinds = [b.kind for b in e.scenario.bodies]
    rocks = [i for i, k in enumerate(kinds) if k == "asteroid"]
    hosts = [*rocks[:20], kinds.index("station")]
    traffic = [e.add_parked_ship("hauler", rock, float(k)) for k, rock in enumerate(rocks[:20])]
    e.ships.energy[traffic] = 1e9

    def throw(at: np.ndarray, vel: np.ndarray, distance: float, speed: float) -> None:
        a = rng.uniform(0, 2 * np.pi)
        side = np.array([np.cos(a), np.sin(a)])
        e.add_ship("miner", at + distance * side, vel - speed * side)

    for _ in range(1200):
        for i in traffic:
            if i not in e.trips and (e.tick + i) % 25 == 0 and e.ships.status[i] != ShipStatus.LOST:
                e.go_to(i, int(rng.choice(rocks[:20])), 0.8)
        if e.tick % 40 == 0:
            host = int(rng.choice(hosts))
            c, v = e.bodies.state(float(e.tick), host)
            throw(c[0], v[0], e.bodies.radius[host] + 4.0, 0.4)
            ship = int(rng.choice(traffic))
            throw(e.ships.pos[ship].copy(), e.ships.vel[ship].copy(), 4.0, 0.5)
        if e.tick % 300 == 0:
            throw(np.zeros(2), np.zeros(2), e.bodies.radius[0] + 20.0, 2.0)
            throw(np.zeros(2), np.zeros(2), e.scenario.boundary - 5.0, -2.0)
        trace.step()
    return trace


def transfers(name: str, seed: int) -> Trace:
    """Haulers that go to the miners of the nearby asteroids. Some of the miners do not wait."""
    scenario, rng = load_scenario(name, np.random.default_rng(seed)), np.random.default_rng(seed)
    e = Engine(replace(scenario, ships=()))
    trace = Trace(e)
    rocks = [i for i, b in enumerate(e.scenario.bodies) if b.kind == "asteroid"][:20]
    miners = [e.add_parked_ship("miner", rock) for rock in rocks[::2]]
    haulers = [e.add_parked_ship("hauler", rock) for rock in rocks[1::2]]
    e.ships.energy[:] = 1e9
    for _ in range(1200):
        if e.tick % 100 == 0:
            for i in haulers:
                if i not in e.trips:
                    e.meet(i, int(rng.choice(miners)), 0.8)
        if e.tick % 150 == 50:
            i = int(rng.choice(miners))
            if i not in e.trips:
                e.go_to(i, int(rng.choice(rocks)), 0.8)
        for x in trace.step():
            if x.kind == "meeting":
                e.exchange(x.ship, x.data["other"], 1.0, 0.0)
    return trace


CASES = [(agents, "base", 1), (agents, "base", 2), (agents, "planetary", 1), (agents, "planetary", 2),
         (accidents, "base", 1), (accidents, "planetary", 2), (transfers, "base", 1), (stations, "base", 1),
         (levels, "base", 1)]


def run(case: tuple) -> tuple[str, Counter]:
    kind, name, seed = case
    trace = kind(name, seed)
    return f"{kind.__name__} {name} {seed}: {trace.hash.hexdigest()}", trace.kinds


if __name__ == "__main__":
    seen = Counter()
    with ProcessPoolExecutor(len(CASES)) as pool:
        for line, kinds in pool.map(run, CASES):
            print(line)
            seen += kinds
    print("events:", dict(sorted(seen.items())))
    if missing := KINDS - seen.keys():
        raise SystemExit(f"never happened: {sorted(missing)}")

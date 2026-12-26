"""The Mesa model: the engine, the environment, the network and the agents, tick by tick."""

from __future__ import annotations

from collections import Counter

import mesa
import numpy as np

from hive_orbit.agents.messages.acl import Message
from hive_orbit.agents.messages.network import Network
from hive_orbit.agents.ships.collector import Collector
from hive_orbit.agents.ships.founder import Founder
from hive_orbit.agents.ships.hauler import Hauler
from hive_orbit.agents.ships.miner import Miner
from hive_orbit.agents.ships.ship import ShipAgent
from hive_orbit.agents.stations.founding import supplies
from hive_orbit.agents.stations.station import Station
from hive_orbit.physics import Engine, Event, load_scenario
from hive_orbit.physics.ships import ShipStatus
from hive_orbit.physics.space.orbits import Vectors
from hive_orbit.settings import Settings, load_settings, read_scenario

from .environment import Environment
from .metrics import collector_of_metrics, measure_station

METRICS_INTERVAL = 50
NEWS = ("founded", "upgraded", "derelict", "impact", "left_world")  # events that the statistics list one by one


class HiveOrbit(mesa.Model):
    """`seed` decides everything: the same one always gives the same simulation.

    `settings` are the parameters, those of the scenario if not given. The others say how the simulation
    starts, and override the scenario too: see `load_scenario`. Each initial station has the whole
    `stock`, or a part of it with `stations.shared_stock`."""

    def __init__(
        self, scenario: str = "base", seed: int = 1, world_scale: float | None = None,
        settings: Settings | None = None, stations: int = 1, fleet: dict[str, int] | None = None,
        slots: int | None = None, stock: dict[str, float] | None = None,
    ) -> None:
        super().__init__(rng=seed)
        self.settings = settings or load_settings(scenario)
        self.engine = Engine(
            load_scenario(scenario, np.random.default_rng(seed), world_scale, stations, fleet, slots, self.settings)
        )
        self.environment = Environment(
            self.engine, self.settings, stock or read_scenario(scenario)["stock"], self.rng)
        self.calls: Counter[str] = Counter()  # outcomes of the calls for proposals, for the metrics
        self.ships: dict[int, ShipAgent] = {}
        stations = {self.engine.bodies.bodies[b].name: b for b in self.environment.stations}
        self.network = Network(self.engine.scenario.parameters.communication_radius, self._position, set(stations))
        self.stations = {name: Station(self, b) for name, b in stations.items()}
        for ship in range(len(self.engine.ships)):
            self.add_ship(ship)
        self.delivered: list[Message] = []  # messages that arrived in the last tick
        self.events: list[Event] = []  # of the last tick, from the engine
        self.happened: Counter[str] = Counter()  # events of each kind so far, for the metrics
        self.news: list[Event] = []  # those worth telling, so far
        self.metrics = collector_of_metrics()
        self._measure()

    def add_ship(self, ship: int) -> None:
        kinds = {"miner": Miner, "hauler": Hauler, "collector": Collector, "founder": Founder}
        self.ships[ship] = kinds[self.engine.ships.hull[ship]](self, ship)

    def open_station(self, founder: Founder) -> None:
        """A founder becomes a station, with what it has on board."""
        stock, energy = supplies(self.settings, self.engine.scenario.hulls["collector"].energy_capacity)
        body = self.engine.open_site(founder.ship)
        if body is None:
            return
        self.ships.pop(founder.ship).remove()
        self.environment.add_station(body, stock, founder.energy + energy)
        name = self.engine.bodies.bodies[body].name
        self.network.bridges.add(name)
        self.stations[name] = Station(self, body)

    def name_of(self, ship: int) -> str:
        """The name of the agent of a ship. Names count from 1, like the ones on the map."""
        return f"{self.engine.ships.hull[ship]}-{ship + 1}"

    @staticmethod
    def ship_of(name: str) -> int:
        return int(name.rsplit("-", 1)[1]) - 1

    def _position(self, name: str) -> Vectors | None:
        if name in self.stations:
            return self.engine.bodies.state(float(self.engine.tick), self.stations[name].body)[0][0]
        ship = self.ship_of(name)
        return self.engine.ships.pos[ship] if ship in self.ships else None

    def near_station(self, station: Station) -> list[str]:
        """Names of the miners and haulers that hear a station."""
        d = np.linalg.norm(self.engine.ships.pos - self._position(station.name), axis=1)
        return [a.name for i, a in self.ships.items() if d[i] <= self.network.radius and a.hull != "collector"]

    def step(self) -> None:
        self.delivered = self.network.deliver()
        self.environment.updated.clear()
        self.environment.marked.clear()
        self.agents.do("perceive")
        self.agents.shuffle_do("act")
        self._break_batteries()
        self.events = self.engine.step()
        for e in self.events:
            if e.ship in self.ships:
                self.ships[e.ship].events.append(e)
            if e.kind == "docking":
                self.stations[e.data["body"]].events.append(e)
            if e.ship in self.ships and self.engine.ships.status[e.ship] == ShipStatus.LOST:
                self.ships.pop(e.ship).remove()
        self.happened.update(e.kind for e in self.events)
        self.news += [e for e in self.events if e.kind in NEWS]
        self.environment.collect(self.engine.power())
        if self.engine.tick % METRICS_INTERVAL == 0:
            self._measure()

    def _measure(self) -> None:
        self.metrics.collect(self)
        for station in self.stations.values():
            self.metrics.add_table_row("stations", measure_station(station))

    def _break_batteries(self) -> None:
        """Faults of the ships on a trip, for the experiments on recovery."""
        if self.settings.ships.fault_rate > 0:
            for ship in self.engine.trips:
                if self.engine.ships.hull[ship] != "collector" and self.rng.random() < self.settings.ships.fault_rate:
                    self.engine.ships.energy[ship] *= 0.3

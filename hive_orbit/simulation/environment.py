"""What the agents act on besides the physics: deposits, beacons, the warehouses of the stations
and what the ore on board is made of. It decides nothing.
"""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
from numpy.typing import NDArray

from hive_orbit.agents.messages.ontology import Cargo, Site
from hive_orbit.physics import Engine
from hive_orbit.physics.ships import ShipStatus
from hive_orbit.physics.space.orbits import Vectors
from hive_orbit.settings import Settings
from hive_orbit.settings.asteroids import MATERIALS, SpectralClass

from .energy import equal_parts, to_builders


class Warehouse:
    """What a station owns."""

    def __init__(self, stock: NDArray[np.float64], energy: float) -> None:
        self.stock, self.energy = stock, energy
        self.saved = 0.0  # part of the energy that the station keeps for what it builds
        self.delivered = np.zeros(len(MATERIALS))  # ore, before the furnaces
        self.received = 0.0  # energy from the ring so far
        self.recharged = 0.0  # energy given to the ships so far

    def spend(self, materials: NDArray[np.float64], energy: float) -> None:
        """What a new ship costs."""
        self.stock -= materials
        self.energy -= energy


class Environment:
    def __init__(
        self, engine: Engine, settings: Settings, stock: Mapping[str, float], rng: np.random.Generator
    ) -> None:
        self.engine, self.settings = engine, settings
        self.classes, rocks = settings.asteroids.classes, settings.asteroids
        bodies, k = engine.scenario.bodies, engine.scenario.world_scale
        self.asteroids = np.array([i for i, b in enumerate(bodies) if b.kind == "asteroid"], dtype=np.int64)
        self.names = {b.name: i for i, b in enumerate(bodies)}
        # hidden until somebody digs there
        self._grade = {a: rocks.grade(self.spectral_class(a), float(rng.random())) for a in self.asteroids.tolist()}
        self._initial = {a: rocks.ore_per_area * (bodies[a].radius / k) ** 2 for a in self.asteroids.tolist()}
        self._left = dict(self._initial)
        self.beacons: dict[int, Site] = {}  # by asteroid: they stay when the miner leaves
        self.updated: set[int] = set()  # beacons written in this tick
        self.marks: dict[int, int] = {}  # by asteroid: the last tick at which a hauler was waiting there
        self.marked: set[int] = set()  # in this tick
        self.mined = np.zeros(len(MATERIALS))  # by everybody, so far
        self._on_board: dict[int, NDArray[np.float64]] = {}  # materials in the hold, by ship
        self.stations = list(engine.harbors)
        self.first_stations = tuple(self.stations)  # everybody knows these: news of the others has to spread
        self.founders: dict[int, int] = {}  # by site of a station that is not there yet, -1 until it is built
        self.builders: dict[int, int] = {}  # the station that built each collector
        n = len(self.stations) if settings.stations.shared_stock else 1
        self.warehouses = {
            b: Warehouse(np.array([float(stock[m]) / n for m in MATERIALS]), float(stock["energy"]) / n)
            for b in self.stations
        }

    # --- what everybody can see ---------------------------------------------------------

    def spectral_class(self, asteroid: int) -> SpectralClass:
        return self.classes[self.engine.scenario.bodies[asteroid].data["spectral_class"]]

    def positions(self) -> Vectors:
        """Of the asteroids, now, in the order of `asteroids`."""
        return self.engine.bodies.state(float(self.engine.tick), self.asteroids)[0]

    def cargo(self, ship: int) -> Cargo:
        return Cargo(*(float(x) for x in self._on_board.get(ship, np.zeros(len(MATERIALS)))))

    # --- on an asteroid -------------------------------------------------------------------

    def survey(self, asteroid: int) -> tuple[float, float]:
        """Grade and remaining share: only for those who are digging there."""
        return self._grade[asteroid], self._left[asteroid] / self._initial[asteroid]

    def dig(self, ship: int) -> float:
        """One tick of work of a miner: how much ore it has put on board."""
        e, a = self.engine, int(self.engine.ships.body[ship])
        grade, share = self.survey(a)
        room = e.scenario.hulls[e.ships.hull[ship]].capacity - e.cargo(ship)
        ore = max(min(self.settings.mining.dig_rate * grade * share, room, self._left[a],
                      float(e.ships.energy[ship]) / self.settings.mining.dig_cost), 0.0)
        if not e.dig(ship, ore, ore * self.settings.mining.dig_cost):
            return 0.0
        self._left[a] -= ore
        metal = self.spectral_class(a).metal
        materials = ore * np.array([metal, 1 - metal])
        self.mined += materials
        self._add(ship, materials)
        return ore

    def exchange(self, ship: int, other: int, energy: float, cargo: float) -> bool:
        """The same as `Engine.exchange`, for the materials as well."""
        giver = other if cargo > 0 else ship
        amount = self.engine.cargo(giver)
        if not self.engine.exchange(ship, other, energy, cargo):
            return False
        moved = self._on_board.get(giver, np.zeros(len(MATERIALS))) * (cargo / amount if amount > 0 else 0.0)
        self._add(other, -moved)
        self._add(ship, moved)
        return True

    def write_beacon(self, asteroid: int, site: Site) -> None:
        self.beacons[asteroid] = site
        self.updated.add(asteroid)

    def leave_mark(self, asteroid: int, tick: int) -> None:
        self.marks[asteroid] = tick
        self.marked.add(asteroid)

    # --- new stations ----------------------------------------------------------------------

    def add_station(self, body: int, stock: NDArray[np.float64], energy: float) -> None:
        """The founder has opened: its warehouse has only what it brought."""
        del self.founders[body]
        self.stations.append(body)
        self.warehouses[body] = Warehouse(stock, energy)

    def has_collectors(self, station: int) -> bool:
        """Whether it has built one that is in the ring, or on its way."""
        status = self.engine.ships.status
        return any(builder == station and status[ship] != ShipStatus.LOST for ship, builder in self.builders.items())

    # --- at a terminal --------------------------------------------------------------------

    def unload(self, ship: int) -> bool:
        """One tick of unloading. False when the hold is empty."""
        amount = self.engine.cargo(ship)
        part = min(self.settings.stations.unload_rate, amount)
        if part <= 1e-9 or not self.engine.unload(ship, part):
            return False
        moved = self._on_board[ship] * (part / amount)
        self._add(ship, -moved)
        station = int(self.engine.ships.body[ship])
        warehouse = self.warehouses[station]
        warehouse.stock += moved * self.settings.stations.yields[self.engine.harbors[station].level - 1]
        warehouse.delivered += moved
        return True

    def recharge(self, ship: int) -> None:
        """One tick of recharge, if the station has energy."""
        s = self.engine.ships
        warehouse = self.warehouses[int(s.body[ship])]
        part = min(self.settings.stations.recharge_rate, float(s.energy_capacity[ship] - s.energy[ship]),
                   warehouse.energy - warehouse.saved)
        if part > 0 and self.engine.recharge(ship, part):
            warehouse.energy -= part
            warehouse.recharged += part

    # ----------------------------------------------------------------------------------------

    def collect(self, energy: float) -> None:
        """The energy that the ring has gathered in a tick reaches the stations."""
        rule = equal_parts if self.settings.ring.shared else to_builders
        for station, part in rule(self, energy).items():
            self.warehouses[station].energy += part
            self.warehouses[station].received += part

    def _add(self, ship: int, materials: NDArray[np.float64]) -> None:
        self._on_board[ship] = np.maximum(self._on_board.get(ship, np.zeros(len(MATERIALS))) + materials, 0.0)

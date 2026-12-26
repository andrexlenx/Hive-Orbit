"""What Miners, Haulers and collectors share: beliefs, trips, the way to a terminal and the
call for help of a ship that cannot move any more."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from enum import StrEnum
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

from hive_orbit.agents.agent import FipaAgent
from hive_orbit.agents.messages.acl import Message, Performative, Protocol
from hive_orbit.agents.messages.contract_net import Initiator
from hive_orbit.agents.messages.ontology import Content, Dock, Mark, Need, Rescue, Site, SiteReport, Terminal
from hive_orbit.physics import Trip
from hive_orbit.physics.ships import ShipStatus

if TYPE_CHECKING:
    from hive_orbit.simulation.model import HiveOrbit


class State(StrEnum):
    """What a ship is doing. The browser shows it: see `states` in web/src/i18n."""

    IDLE = "idle"  # it has to decide where to go
    HOMEWARD = "homeward"
    QUEUEING = "queueing"
    ASSIGNED = "assigned"  # it has a terminal, not yet the way there
    DOCKING = "docking"
    DOCKED = "docked"
    LEAVING = "leaving"  # it wants to go home, but cannot leave yet
    STRANDED = "stranded"  # no energy to go anywhere
    # miner
    EXPLORING = "exploring"
    TO_SITE = "to-site"
    DIGGING = "digging"
    FULL = "full"
    # hauler
    PATROLLING = "patrolling"
    LISTENING = "listening"
    TO_MINER = "to-miner"
    LOADING = "loading"
    TO_RESCUE = "to-rescue"
    # collector
    TO_RING = "to-ring"
    INSTALLED = "installed"
    # founder
    TO_PLACE = "to-place"
    OPENING = "opening"


TRAVELLING = (State.HOMEWARD, State.EXPLORING, State.TO_SITE, State.PATROLLING, State.TO_MINER, State.TO_RESCUE,
              State.TO_RING, State.TO_PLACE)
AT_STATION = (State.QUEUEING, State.ASSIGNED, State.DOCKING, State.DOCKED)


class ShipAgent(FipaAgent):
    def __init__(self, model: HiveOrbit, ship: int) -> None:
        self.ship = ship
        self.hull = model.engine.ships.hull[ship]
        super().__init__(model, model.name_of(ship))
        self.state = State.IDLE
        self.since = self.tick  # when it entered this state
        self.ready = self.tick  # no attempts before this tick
        self.needs: dict[str, Need] = {}  # by station, the latest news
        self.home = self.environment.stations[0]  # station where it would go now
        self.sites: dict[int, Site] = {}  # by asteroid, the latest news
        self.waiting: dict[int, tuple[float, int]] = {}  # cargo at each asteroid, and the tick of the news
        self.marks: dict[int, int] = {}  # by asteroid, the last tick at which a hauler was waiting there
        self.dock_request: Message | None = None
        self.terminal = -1
        self.rescue = Initiator(self, "rescue", "cargo", "arrival")
        self.next_call = 0  # tick of the next call for help
        self.call_gap = self.behaviour.contracts.rescue_interval

    # --- what it can read of itself and around ---------------------------------------------

    @property
    def energy(self) -> float:
        return float(self.engine.ships.energy[self.ship])

    @property
    def battery(self) -> float:
        return float(self.engine.ships.energy_capacity[self.ship])

    @property
    def load(self) -> float:
        return self.engine.cargo(self.ship)

    @property
    def capacity(self) -> float:
        return self.engine.scenario.hulls[self.hull].capacity

    @property
    def status(self) -> int:
        return int(self.engine.ships.status[self.ship])

    @property
    def body(self) -> int:
        return int(self.engine.ships.body[self.ship])

    @property
    def need(self) -> Need:
        """What is missing at the station where it would go, as far as it knows."""
        name = self._name(self.home)
        return self.needs.get(name) or Need(name, 1.0, 1.0, 0, 2, -1)

    def _name(self, body: int) -> str:
        return self.engine.bodies.bodies[body].name

    def in_range(self, *hulls: str) -> list[str]:
        """Names of the ships of those kinds that would hear a message."""
        ships = self.engine.neighbors(self.ship, self.model.network.radius)
        return [self.model.name_of(i) for i in ships if self.engine.ships.hull[i] in hulls]

    def distances(self) -> NDArray[np.float64]:
        """From each asteroid, at world scale 1."""
        d = np.linalg.norm(self.environment.positions() - self.engine.ships.pos[self.ship], axis=1)
        return d / self.engine.scenario.world_scale

    # --- perception --------------------------------------------------------------------------

    def perceive(self) -> None:
        super().perceive()
        news, e = self.behaviour.news, self.environment
        if (news.beacons or news.marks) and (self.tick + self.ship) % 10 == 0:
            near = self.distances() * self.engine.scenario.world_scale <= self.model.network.radius
            for a in e.asteroids[near].tolist():
                if a in e.beacons:
                    self.learn(e.beacons[a])
                if a in e.marks:
                    self.learn_mark(a, e.marks[a])
        for e in self.events:
            self.notice(e.kind, e.data)
        self.events = []

    def hear(self, content: Content) -> None:
        if isinstance(content, Need):
            known = self.needs.get(content.station)
            if known is None or content.tick > known.tick:
                self.needs[content.station] = content
        elif isinstance(content, SiteReport):
            for site in content.sites:
                self.learn(site)
            for mark in content.marks:
                if mark.asteroid in self.environment.names:
                    self.learn_mark(self.environment.names[mark.asteroid], mark.tick)

    def learn(self, site: Site) -> None:
        a = self.environment.names.get(site.asteroid, -1)
        if a >= 0 and (a not in self.sites or self.sites[a].tick < site.tick):
            self.sites[a] = site
            self.expect_cargo(a, site.waiting, site.tick)

    def learn_mark(self, asteroid: int, tick: int) -> None:
        self.marks[asteroid] = max(self.marks.get(asteroid, tick), tick)

    def expect_cargo(self, asteroid: int, amount: float, tick: int) -> None:
        if asteroid not in self.waiting or self.waiting[asteroid][1] < tick:
            self.waiting[asteroid] = (amount, tick)

    def notice(self, kind: str, data: dict) -> None:
        """Something happened to this ship."""
        if kind == "arrival":
            if data["body"] in self.model.stations:
                self.enter(State.QUEUEING)
                self.dock_request = None
            else:
                self.arrived()
        elif kind == "docking":
            self.enter(State.DOCKED)
        elif kind == "derelict":
            self.stop()
            self.enter(State.STRANDED)

    def arrived(self) -> None:
        """It is at an asteroid."""

    def stop(self) -> None:
        """Give up what it was doing for others or asking them."""

    # --- decisions ---------------------------------------------------------------------------

    def act(self) -> None:
        for m, content in self.mail:
            if not self.handle(m, content):
                self.not_understood(m)
        if self.status == ShipStatus.BRAKING:
            return
        if self.state in TRAVELLING and self.status == ShipStatus.IN_FLIGHT and self.ship not in self.engine.trips:
            self.stop()  # the ship it was going to is no longer there
            self.enter(State.IDLE)
        if self.state == State.STRANDED:
            self._ask_for_rescue()
        elif self.state in AT_STATION:
            self._use_station()
        elif self.state == State.LEAVING:
            self.go_home()
        else:
            self.work()

    def work(self) -> None:
        raise NotImplementedError

    def handle(self, m: Message, content: Content) -> bool:
        """React to a message of a conversation. False if it makes no sense for this agent."""
        if m.protocol == Protocol.REQUEST:
            return self._hear_from_station(m, content)
        if m.conversation_id == self.rescue.conversation:
            if self.rescue.handle(m, content):
                self.recovered()
            return True
        return m.performative == Performative.NOT_UNDERSTOOD

    def recovered(self) -> None:
        self.enter(State.LEAVING)

    def enter(self, state: State) -> None:
        self.state, self.since = state, self.tick

    def later(self) -> None:
        self.ready = self.tick + self.behaviour.trips.retry

    # --- trips ---------------------------------------------------------------------------------

    def affordable(self, estimate: Callable[[float], Trip | None], keep: float, paces: Iterable[float]) -> Trip | None:
        """The fastest trip that leaves enough energy. If there is no route at one pace there is
        none at the others, and it takes long to find out."""
        for pace in paces:
            trip = estimate(pace)
            if trip is None:
                return None
            if trip.energy * self.behaviour.trips.margin + keep <= self.energy:
                return trip
        return None

    def stations_by_wait(self, ship: int | None = None) -> list[int]:
        """The stations that it knows, from the one where a ship, this one if not given, would be served first:
        about how long the trip takes, plus the queue there according to the latest news."""
        e, b = self.environment, self.behaviour
        stations = [i for i in e.stations if i in e.first_stations or self._name(i) in self.needs]
        if len(stations) == 1:
            return stations
        e, i = self.engine, self.ship if ship is None else ship
        d = np.linalg.norm(e.bodies.state(float(self.tick), stations)[0] - e.ships.pos[i], axis=1)
        thrust = b.trips.home_paces[0] * e.scenario.hulls[e.ships.hull[i]].thrust / e.ships.mass[i]
        wait = 2 * np.sqrt(d / thrust)  # it speeds up for half of the way, then it slows down
        for k, station in enumerate(stations):
            news = self.needs.get(self._name(station))
            if news is not None:
                wait[k] += b.trips.turn * news.queue * 2 / news.terminals * np.exp(-(self.tick - news.tick) / b.news.queue_lifetime)
        return [stations[k] for k in np.argsort(wait, kind="stable")]

    def choose_home(self) -> int:
        self.home = self.stations_by_wait()[0]
        return self.home

    def go_home(self) -> bool:
        """Leave for the first station that it can reach."""
        if self.tick < self.ready:
            return False
        stranded = True
        for station in self.stations_by_wait():
            for pace in self.behaviour.trips.home_paces:
                trip = self.engine.estimate_trip(self.ship, station, pace)
                if trip is None or trip.energy * self.behaviour.trips.margin <= self.energy:
                    break
            if trip is not None and trip.energy > self.energy:
                continue  # even the slowest is too expensive
            stranded = False
            if self.engine.start(trip) is not None:
                self.home = station
                self.enter(State.HOMEWARD)
                return True
        if stranded:
            self.stop()
            self.enter(State.STRANDED)
        else:
            self.enter(State.LEAVING)
            self.later()
        return False

    # --- at the station ----------------------------------------------------------------------

    def _use_station(self) -> None:
        if self.behaviour.news.reports and (self.tick + self.ship) % self.behaviour.news.report_interval == 0:
            self._report()
        if self.state == State.QUEUEING:
            if self.dock_request is None and self.ship in self.engine.queue(self.body):
                station = self._name(self.body)
                action = Dock(station, self.environment.cargo(self.ship), self.energy)
                self.dock_request = self.send(Performative.REQUEST, [station], action, Protocol.REQUEST)
        elif self.state == State.ASSIGNED:
            if self.engine.dock(self.ship, self.terminal) is not None:
                self.enter(State.DOCKING)
        elif self.state == State.DOCKED:
            unloading = self.environment.unload(self.ship)
            self.environment.recharge(self.ship)  # in the same tick: neither waits for the other
            if unloading:
                return
            enough = (self.tick - self.since > self.behaviour.station.longest_service
                      and self.energy > self.behaviour.station.enough_charge * self.battery)
            if (enough or self.energy >= self.battery - 0.01) and self.tick >= self.ready:
                self.work()

    def _hear_from_station(self, m: Message, content: Content) -> bool:
        if self.dock_request is None or m.conversation_id != self.dock_request.conversation_id:
            return True  # about a request that no longer matters
        if m.performative == Performative.INFORM and isinstance(content, Terminal):
            if self.state == State.QUEUEING:
                self.terminal = content.number
                self.enter(State.ASSIGNED)
        elif m.performative in (Performative.REFUSE, Performative.FAILURE):
            self.dock_request = None
            if self.state == State.ASSIGNED:
                self.enter(State.QUEUEING)
        return True

    def _report(self) -> None:
        """Like the dance of the bees: those who wait tell each other where it is worth going."""
        most = self.behaviour.news.report_sites
        sites = sorted(self.sites.values(), key=lambda s: -s.tick)[:most]
        marks = [Mark(self._name(a), tick) for a, tick in sorted(self.marks.items(), key=lambda m: -m[1])[:most]]
        listeners = self.in_range("miner", "hauler")
        if (sites or marks) and listeners:
            self.send(Performative.INFORM, listeners, SiteReport(tuple(sites), tuple(marks)))

    # --- without energy ------------------------------------------------------------------------

    def _ask_for_rescue(self) -> None:
        """Again and again, but less and less often while nobody accepts."""
        b = self.behaviour
        self.rescue.step()
        if self.rescue.contract is not None:
            self.call_gap = b.contracts.rescue_interval
        if self.rescue.busy or self.tick < self.next_call:
            return
        self.next_call = self.tick + self.call_gap
        if self.status != ShipStatus.DERELICT and self.go_home():
            return  # the bodies have moved, and now it can make it
        s, i = self.engine.ships, self.ship
        heard = self.rescue.call(
            Rescue(self.name, tuple(s.pos[i].tolist()), tuple(s.vel[i].tolist()),
                   self.environment.cargo(i), self.energy),
            self.in_range("hauler"))
        if heard:
            self.call_gap = min(2 * self.call_gap, b.contracts.longest_rescue_interval)

"""A station pays for its next level, closes while it changes shape, and then makes more out of its ore."""
import json
from dataclasses import replace

import numpy as np
import pytest

from hive_orbit.agents.messages.ontology import Need, Terminal, decode
from hive_orbit.agents.ships.ship import State
from hive_orbit.physics import Engine, load_scenario
from hive_orbit.physics.orders import BAY_CLEARANCE
from hive_orbit.physics.places.docking import FREE, GATE_DISTANCE, LEVELS
from hive_orbit.physics.ships import ShipStatus
from hive_orbit.server.session import Session

from .test_founding import alone, step_until, want


@pytest.fixture
def model(monkeypatch):
    return alone(monkeypatch)


def raise_to(station, level):
    while station.harbor.level < level:
        assert station.engine.upgrade(station.body)


# --- the shape -------------------------------------------------------------------------------------


@pytest.mark.parametrize("level", LEVELS)
def test_there_is_room_for_a_ship_in_every_place(level):
    places = np.array([p.at for p in (*level.terminals, *level.bays)])
    apart = np.linalg.norm(places[:, None] - places[None], axis=2) + 100 * np.eye(len(places))
    assert apart.min() > BAY_CLEARANCE
    assert np.linalg.norm(places, axis=1).max() + 1.3 < GATE_DISTANCE


@pytest.mark.parametrize("level", [1, 2, 3])
def test_a_ship_can_leave_from_every_bay(level):
    e = Engine(replace(load_scenario("base", np.random.default_rng(1)), ships=()))
    station, = e.harbors
    assert all(e.upgrade(station) for _ in range(level - 1))
    ships = [e.build(station, "hauler", bay=k) for k in range(len(LEVELS[level - 1].bays))]
    assert None not in ships and e.build(station, "hauler") is None and not e.upgrade(station)
    rocks = [i for i, b in enumerate(e.bodies.bodies) if b.kind == "asteroid"]
    while FREE not in e.harbors[station].bays or any(e.ships.status[i] == ShipStatus.DOCKED for i in ships):
        for i in ships:
            if e.ships.status[i] == ShipStatus.DOCKED and i not in e.trips:
                e.go_to(i, rocks[i], 0.6)
        assert not [x for x in e.step() if x.kind == "contact"]
        assert e.tick < 1000
    assert all(e.upgrade(station) for _ in range(3 - level)) and not e.upgrade(station)


# --- the decision ----------------------------------------------------------------------------------


def test_a_station_upgrades_when_it_pays_and_only_with_the_energy(model):
    station, = model.stations.values()
    assert station.upgrading.stimulus() == 0  # no ore has arrived yet
    station.upgrading.inflow = 0.016  # with 16 to pay and a quarter more material, it pays for itself in 4000 ticks
    assert station.upgrading.stimulus() == pytest.approx(0.25)
    assert station.production.responses()["upgrade"] == pytest.approx(0.5)
    station.warehouse.energy = 20.0  # less than 15 and the reserve
    assert station.upgrading.stimulus() == 0


def test_near_the_end_of_the_ring_it_is_too_late(model):
    station, = model.stations.values()
    station.upgrading.inflow = 0.016
    ring = model.engine.ring.slots
    ring[24:] = 0
    assert station.upgrading.stimulus() == 0  # 24 collectors take 96, and a quarter of it is 1.5 times the cost
    ring[24] = FREE
    assert station.upgrading.stimulus() > 0


def test_without_upgrades_a_station_never_thinks_of_them(monkeypatch):
    model = alone(monkeypatch, changes={"stations.last_level": 1})
    station, = model.stations.values()
    station.upgrading.inflow = 1.0
    assert station.production.responses()["upgrade"] == 0


@pytest.mark.parametrize(("first", "last", "seen"), [(1, 3, [1, 2, 3]), (2, 3, [2, 3]), (1, 2, [1, 2]), (2, 2, [2]), (3, 3, [3])])
def test_a_station_goes_from_its_first_level_to_the_last_one(monkeypatch, first, last, seen):
    model = alone(monkeypatch, stations=2, changes={"stations.first_level": first, "stations.last_level": last})
    assert [s.harbor.level for s in model.stations.values()] == [first, first]
    station = next(iter(model.stations.values()))
    assert station.need().terminals == len(LEVELS[first - 1].terminals)
    station.upgrading.inflow, levels = 1.0, [first]
    while station.production.responses()["upgrade"] > 0:
        raise_to(station, station.harbor.level + 1)
        levels.append(station.harbor.level)
    assert levels == seen and station.upgrading.complete
    assert model.engine.step() == [] or first < last  # to start at a level is not an upgrade


def test_a_new_station_begins_at_level_1(monkeypatch):
    model = alone(monkeypatch, changes={"stations.first_level": 3})
    site = model.engine.add_site("MegaStation-2", model.engine.find_place())
    model.engine.world.open_site(site)
    assert [h.level for h in model.engine.harbors.values()] == [3, 1]


def test_it_thinks_of_other_stations_at_the_last_level_with_its_terminals_in_use(model):
    station, = model.stations.values()
    station.terminals.crowd, station.terminals.load = 10.0, 2.0
    for level in (1, 2):
        raise_to(station, level)
        assert station.founding.stimulus() == 0
    raise_to(station, 3)
    needed = model.settings.behaviour.station.founding_load
    station.terminals.load = needed - 0.01
    assert station.founding.stimulus() == 0
    station.terminals.crowd, station.terminals.load = 0.0, needed
    assert station.founding.stimulus() > 0 and station.upgrading.stimulus() == 0
    station.warehouse.energy = 40.0  # less than 37 and the reserve: it would build nothing while it waits
    assert station.founding.stimulus() == 0


def test_the_load_counts_the_ships_at_the_terminals_and_in_the_queue(model):
    station, = model.stations.values()
    raise_to(station, 3)
    terminals = station.terminals
    terminals.load, terminals.queue, terminals.assigned = 0.0, [], {}
    station.harbor.terminals[:] = FREE
    station.harbor.terminals[0] = 1
    terminals.assigned = {0: None, 1: None}  # the first ship has just arrived, the second is on its way
    terminals.queue = [None]
    for _ in range(200):
        terminals.measure_queue()
    assert terminals.load == pytest.approx(3 / 6, abs=0.001)


# --- the work --------------------------------------------------------------------------------------


def test_an_upgrade_from_start_to_end(model):
    station, = model.stations.values()
    rules, production = model.settings.stations, station.production
    want(station, "upgrade")
    before = station.warehouse.stock.copy(), station.warehouse.energy
    step_until(model, lambda: production.works, 3)
    cost = rules.upgrades.level_2
    assert before[0] - station.warehouse.stock == pytest.approx([cost.metal, cost.silicate])
    assert before[1] - station.warehouse.energy == pytest.approx(cost.energy)
    station.warehouse.stock[:] = 0  # nothing else is built
    start = model.engine.tick
    step_until(model, lambda: station.upgrading.closed, rules.upgrade_time + 1)
    assert station.harbor.level == 1
    step_until(model, lambda: station.harbor.level == 2, rules.refit_time + 2)
    assert model.engine.tick - start == pytest.approx(rules.upgrade_time + rules.refit_time, abs=3)
    assert not station.upgrading.closed and not station.upgrading.possible()  # not so soon
    assert station.need().terminals == 4
    assert [(e.kind, e.data) for e in model.events] == [("upgraded", {"body": station.name, "level": 2})]


def test_a_closed_station_waits_for_its_ships_and_calls_nobody(model):
    station, = model.stations.values()
    docked, waiting = (model.engine.add_parked_ship("hauler", station.body) for _ in range(2))
    for ship in (docked, waiting):
        model.engine.ships.energy[ship] = 1.0  # they want to recharge
        model.add_ship(ship)
        model.ships[ship].enter(State.QUEUEING)
    model.engine.dock(docked, 0)
    station.upgrading.close()
    given = []

    def follow():
        model.step()
        given.extend(m for m in model.delivered if isinstance(decode(m.content), Terminal))

    while (station.harbor.terminals != FREE).any():
        follow()
        assert station.harbor.level == 1 and station.upgrading.progress == 0 and model.engine.tick < 2000
    left = model.engine.tick
    while station.harbor.level == 1:
        follow()
    assert not given and model.engine.tick - left == pytest.approx(model.settings.stations.refit_time, abs=3)
    while not given:
        follow()
    assert model.engine.tick - left < 200


def test_a_ship_in_each_bay(model):
    station, = model.stations.values()
    raise_to(station, 3)
    for _ in range(12):
        if station.production.goal is None:
            want(station, "hauler")
        model.step()
    assert [w.what for w in station.production.works.values()] == ["hauler"] * 4
    step_until(model, lambda: len(model.ships) >= 4, 60)


def test_a_higher_level_makes_more_out_of_the_same_ore(model):
    station, = model.stations.values()
    made = []
    for level in (1, 2, 3):
        raise_to(station, level)
        ship = model.engine.build(station.body, "hauler")
        model.engine.ships.mass[ship] += 1.0
        model.environment._add(ship, np.array([0.5, 0.5]))
        stock, delivered = station.warehouse.stock.sum(), station.warehouse.delivered.sum()
        assert model.environment.unload(ship)
        made.append((station.warehouse.stock.sum() - stock) / (station.warehouse.delivered.sum() - delivered))
        model.engine.world.abandon(ship)
        model.engine.ships.pos[ship] += 50.0
    assert made == pytest.approx(model.settings.stations.yields)


def test_with_more_terminals_a_queue_is_shorter(monkeypatch):
    model = alone(monkeypatch, stations=2)
    near, far = model.stations.values()
    ship = model.engine.build(near.body, "hauler")
    model.add_ship(ship)
    hauler = model.ships[ship]
    waits = []
    for tick, terminals in enumerate((2, 6)):
        hauler.hear(Need(near.name, 0.5, 0.5, 3, terminals, model.engine.tick + tick))
        waits.append(hauler.stations_by_wait()[0])
    assert waits == [far.body, near.body]


# --- what the browser hears ------------------------------------------------------------------------


def test_the_browser_sees_the_station_change():
    s = Session()
    station, = s.model.stations.values()
    s.engine.world.tick = s.model.settings.behaviour.station.first_build
    station.warehouse.stock[:], station.warehouse.energy = 50.0, 400.0
    want(station, "upgrade")
    s.command({"command": "speed", "value": 5})
    messages = []
    while station.harbor.level == 1:
        messages += s.advance()
        assert s.engine.tick < 3000
    messages += s.advance()
    json.dumps(messages, allow_nan=False)
    assert s.init()["bodies"][station.body]["level"] == 2
    assert [(m["id"], m["body"]["level"]) for m in messages if m["type"] == "body"] == [(station.body, 2)]
    shown = [m["stations"][0] for m in messages if m["type"] == "snapshot"]
    assert {what for x in shown for what, _ in x["works"]} >= {"upgrade"}
    refit = [x["refit"] for x in shown if x["refit"] is not None]
    assert refit == sorted(refit) and refit[0] < 0.2 and refit[-1] > 0.8 and shown[-1]["refit"] is None
    assert any(m["type"] == "event" and m["kind"] == "upgraded" for m in messages)

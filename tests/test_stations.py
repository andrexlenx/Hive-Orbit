"""More than one MegaStation: who serves whom, and how they share the ring."""
from dataclasses import replace

import numpy as np
import pytest

from hive_orbit.agents.messages.acl import Performative, Protocol
from hive_orbit.agents.messages.ontology import FillArc, Need, decode
from hive_orbit.agents.ships.ship import State
from hive_orbit.agents.stations.arcs import Arcs
from hive_orbit.agents.stations.production import Work
from hive_orbit.physics import Engine, load_scenario
from hive_orbit.physics.scenario import InvalidStations
from hive_orbit.physics.ships import ShipStatus
from hive_orbit.settings import list_scenarios, load_settings, read_scenario
from hive_orbit.simulation import HiveOrbit


@pytest.fixture
def model(monkeypatch):
    """Three stations and nothing else: each test adds the ships it needs."""
    monkeypatch.setattr("hive_orbit.simulation.model.load_scenario", lambda *a: replace(load_scenario(*a), ships=()))
    return HiveOrbit(stations=3)


def ready_for_a_collector(model, *stations):
    """The next thing that they build is a collector, and they have all it takes."""
    model.engine.world.tick = max(model.engine.tick, model.settings.behaviour.station.first_build)
    for s in model.stations.values():
        s.production.goal = None
    for s in stations:
        s.production.goal, s.production.goal_since = "collector", model.engine.tick
        s.warehouse.stock[:], s.warehouse.energy = 20.0, 100.0


def quiet(model, *but):
    """The others do not start to build by themselves."""
    for s in model.stations.values():
        if s not in but:
            s.production.step = lambda: None


def fill_ring(model, *free):
    """Every slot is taken but some. A miner that never moves stands for all the collectors."""
    ring = model.engine.ring.slots
    ring[:] = model.engine.add_parked_ship("miner", int(model.environment.asteroids[0]))
    ring[list(free)] = -1
    return ring


def run(model, ticks):
    messages = []
    for _ in range(ticks):
        model.step()
        messages += [m for m in model.delivered if m.protocol == Protocol.PROPOSE]
    return messages


# --- the scenarios ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", list_scenarios())
def test_the_stations_share_the_ships_and_each_has_the_whole_stock(name):
    one, many = HiveOrbit(name), HiveOrbit(name, stations=4)
    assert len(many.stations) == 4 == many.engine.scenario.max_stations
    assert len(one.ships) == len(many.ships)
    at = [np.count_nonzero(many.engine.ships.body == s.body) for s in many.stations.values()]
    assert max(at) - min(at) <= 2 and sum(at) == np.count_nonzero(one.engine.ships.body >= 0)

    stock = read_scenario(name)["stock"]
    for model in (one, many):
        for w in model.environment.warehouses.values():
            assert [*w.stock, w.energy] == [stock["metal"], stock["silicate"], stock["energy"]]
    first, second, *_ = many.environment.warehouses.values()
    first.stock[0] += 1.0  # each one has its own
    assert second.stock[0] == stock["metal"]


@pytest.mark.parametrize("name", list_scenarios())
def test_the_stations_can_divide_the_stock(name):
    settings, stock = load_settings(name, {"stations.shared_stock": True}), read_scenario(name)["stock"]
    for n in (1, 4):
        for w in HiveOrbit(name, stations=n, settings=settings).environment.warehouses.values():
            assert [*w.stock, w.energy] == [stock["metal"] / n, stock["silicate"] / n, stock["energy"] / n]


@pytest.mark.parametrize("name", list_scenarios())
def test_ships_travel_between_all_the_stations(name):
    e = Engine(replace(load_scenario(name, np.random.default_rng(1), stations=4), ships=()))
    for start in e.harbors:
        ship = e.build(start, "hauler")
        assert any(e.estimate_trip(ship, end, 0.4) for end in e.harbors if end != start)


@pytest.mark.parametrize("stations", [0, 5])
def test_a_scenario_has_room_for_some_stations_only(stations):
    with pytest.raises(InvalidStations):
        load_scenario("base", np.random.default_rng(1), stations=stations)


# --- energy and queues -------------------------------------------------------------------------


def test_the_energy_of_the_ring_is_shared_equally(model):
    before = [w.energy for w in model.environment.warehouses.values()]
    model.environment.collect(6.0)
    assert [w.energy - b for w, b in zip(model.environment.warehouses.values(), before)] == pytest.approx([2.0] * 3)


def install(model, station, slot):
    """An open collector of a station, already in the ring."""
    e = model.engine
    ship = e.build(station.body, "collector")
    e.world.abandon(ship)
    e.ships.pos[ship] += 50.0  # out of the bay
    e.ships.status[ship], e.ships.opening[ship], e.ring.slots[slot] = ShipStatus.INSTALLED, 1.0, ship
    model.environment.builders[ship] = station.body


def test_the_energy_can_go_to_those_that_built_the_collectors(model):
    first, second, third = model.stations.values()
    model.environment.settings = load_settings("base", {"ring.shared": False})
    model.environment.collect(0.0)  # an empty ring
    for station, slot in ((first, 0), (first, 1), (second, 2), (second, 50)):  # with 1, 2, 1 and no neighbours
        install(model, station, slot)
    before = [s.warehouse.energy for s in (first, second, third)]
    model.environment.collect(model.engine.power())
    gained = [s.warehouse.energy - b for s, b in zip((first, second, third), before, strict=True)]
    power = model.engine.scenario.parameters.collector_power
    assert gained == pytest.approx([1.85 * power, 1.55 * power, 0.0])


def test_the_simulation_knows_who_built_each_collector(model):
    first, second, _ = model.stations.values()
    for s in (first, second):
        s.production.works[0] = Work("collector", 1.0, model.engine.tick, model.engine.tick)
        s.production.step()
    assert model.environment.builders == {0: first.body, 1: second.body}
    assert [model.ships[i].hull for i in (0, 1)] == ["collector", "collector"]


def test_a_ship_uses_the_warehouse_where_it_is_docked(model):
    first, second, _ = model.stations.values()
    ship = model.engine.build(second.body, "hauler", energy=1.0)
    model.engine.ships.mass[ship] += 1.0
    model.environment._add(ship, np.array([0.5, 0.5]))
    before = first.warehouse.stock.copy(), first.warehouse.energy
    model.environment.unload(ship)
    model.environment.recharge(ship)
    assert second.warehouse.delivered.sum() > 0 and second.warehouse.recharged > 0
    assert (first.warehouse.stock == before[0]).all() and first.warehouse.energy == before[1]


def test_a_long_queue_sends_the_ships_elsewhere(model):
    near, *_ = model.stations.values()
    ship = model.engine.build(near.body, "hauler")
    model.add_ship(ship)
    hauler = model.ships[ship]
    assert hauler.choose_home() == near.body
    hauler.hear(Need(near.name, 0.5, 0.5, 20, 2, model.engine.tick))
    assert hauler.choose_home() != near.body
    model.engine.world.tick += 20 * int(model.settings.behaviour.news.queue_lifetime)  # nobody trusts such old news
    assert hauler.stations_by_wait()[0] == min(
        model.environment.stations,
        key=lambda b: np.linalg.norm(model.engine.bodies.state(float(hauler.tick), b)[0][0] - model.engine.ships.pos[ship]))


# --- the arcs of the ring -------------------------------------------------------------------------


def test_the_collector_chooses_its_slot_in_the_arc_agreed(model):
    station, *others = model.stations.values()
    quiet(model, station)
    ready_for_a_collector(model, station)
    messages = run(model, 10)
    station.warehouse.stock[:] = 0  # only this one
    messages += run(model, model.settings.stations.build_time)
    proposal = messages[0]
    assert proposal.performative == Performative.PROPOSE and set(proposal.receivers) == {s.name for s in others}
    assert np.linalg.norm(model._position(station.name) - model._position(others[0].name)) > model.network.radius
    assert {m.sender for m in messages if m.performative == Performative.ACCEPT_PROPOSAL} == set(proposal.receivers)
    arc = decode(proposal.content)
    ring = model.engine.ring.slots
    assert arc.slots == model.settings.behaviour.arcs.slots and np.flatnonzero(ring >= 0)[0] in arc.covers(len(ring))
    assert messages[-1].performative == Performative.INFORM  # the arc is open again
    assert all(not s.arcs.granted for s in others)


def test_two_stations_that_want_the_same_slots_agree_by_themselves(model):
    first, second, _ = model.stations.values()
    quiet(model, first, second)
    ring = fill_ring(model, 10, 60)
    ready_for_a_collector(model, first, second)
    first.arcs.built = 3  # so the second one, which has built less, comes first
    choose = Arcs._choose
    for s in (first, second):
        s.arcs._choose = lambda s=s: FillArc(s.name, 10, 1, s.arcs.built)
    model.step()
    for s in (first, second):
        s.arcs._choose = lambda s=s: choose(s.arcs)
    run(model, 5 + model.settings.stations.build_time)
    assert model.calls["arc refused"] == 1 and model.calls["arc agreed"] == 2
    run(model, 60)
    assert first.arcs.built == 4 and second.arcs.built == 1
    assert all(model.ships[int(ring[slot])].hull == "collector" for slot in (10, 60))


def test_the_last_slot_gets_one_collector(model):
    ring = fill_ring(model, 7)
    ready_for_a_collector(model, *model.stations.values())
    run(model, 400)
    collector, = (i for i, a in model.ships.items() if a.hull == "collector")
    assert ring[7] == collector


def test_a_station_that_does_not_answer_stops_nobody(model):
    station, silent, _ = model.stations.values()
    quiet(model, station)
    silent.act = lambda: None
    ready_for_a_collector(model, station)
    run(model, model.settings.behaviour.arcs.deadline + 3 + model.settings.stations.build_time)
    assert station.arcs.built == 1


def test_the_arcs_never_overlap_in_a_whole_simulation():
    model = HiveOrbit(stations=3)
    n = len(model.engine.ring.slots)
    for _ in range(3000):
        model.step()
        agreed = [slot for s in model.stations.values() if s.arcs.agreed for slot in s.arcs.arc.covers(n)]
        assert len(agreed) == len(set(agreed))
    assert model.calls["arc agreed"] >= 3 and model.engine.harvested > 0
    assert not model.network.sent[Performative.NOT_UNDERSTOOD]
    assert all(w.delivered.sum() > 0 for w in model.environment.warehouses.values())
    assert not any(a.state == State.STRANDED for a in model.ships.values())

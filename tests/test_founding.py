"""Ships take time to build, and one of them can become one more MegaStation."""
import json
from dataclasses import replace

import numpy as np
import pytest

from hive_orbit.agents.messages.ontology import Found, Need, decode
from hive_orbit.agents.ships.ship import State
from hive_orbit.physics import Engine, load_scenario
from hive_orbit.physics.places.docking import FREE, ZONE_RADIUS
from hive_orbit.physics.ships import ShipStatus
from hive_orbit.server.session import SHIP_FIELDS, STATION_HISTORY, Session
from hive_orbit.settings import list_scenarios, load_settings
from hive_orbit.simulation import HiveOrbit

from .test_stations import quiet

FOUNDER = 4000  # ticks, more than a founder needs to be built, travel and open


def alone(monkeypatch, stations=1, changes=None):
    """Stations without ships, rich enough to build whatever they want."""
    monkeypatch.setattr("hive_orbit.simulation.model.load_scenario", lambda *a: replace(load_scenario(*a), ships=()))
    model = HiveOrbit(stations=stations, settings=load_settings("base", changes))
    model.engine.world.tick = model.settings.behaviour.station.first_build
    for s in model.stations.values():
        s.warehouse.stock[:], s.warehouse.energy = 50.0, 400.0
    return model


def want(station, hull):
    station.production.goal, station.production.goal_since = hull, station.tick


def founder_of(model):
    return next((a for a in model.ships.values() if a.hull == "founder"), None)


def step_until(model, done, limit=FOUNDER):
    for _ in range(limit):
        model.step()
        if done():
            return
    raise AssertionError(f"not in {limit} ticks")


# --- the bay -------------------------------------------------------------------------------------


def test_a_ship_takes_its_time_and_the_next_one_starts_when_it_has_left(monkeypatch):
    model = alone(monkeypatch, changes={"stations.founding": False})
    station, = model.stations.values()
    started, built, left = [], [], []
    bay = FREE
    work = None
    for _ in range(400):
        if station.production.goal is None or station.production.goal == "founder":
            want(station, "hauler")
        model.step()
        built += [e.tick for e in model.events if e.kind == "built"]
        if station.production.works.get(0, work) is not work:
            started.append(model.engine.tick - 1)
        if bay != FREE and station.harbor.bays[0] == FREE:
            left.append(model.engine.tick - 1)
        bay, work = station.harbor.bays[0], station.production.works.get(0)
    assert len(built) >= 3 and model.settings.stations.build_time == 40
    assert [b - s for s, b in zip(started, built, strict=False)] == [40] * len(built)
    assert all(0 <= s - gone <= 1 for gone, s in zip(left, started[1:], strict=False))


def test_materials_and_energy_are_spent_when_the_work_starts(monkeypatch):
    model = alone(monkeypatch)
    station, = model.stations.values()
    before = station.warehouse.stock.copy()
    want(station, "miner")
    step_until(model, lambda: station.production.works, 3)
    product = model.settings.stations.costs["miner"]
    assert before - station.warehouse.stock == pytest.approx([product.metal, product.silicate])
    assert not model.ships and station.production.progress(station.production.works[0]) < 0.1


# --- the place -----------------------------------------------------------------------------------


@pytest.mark.parametrize("seed", [1, 3])  # in "planetary", with 1 a planet is too near to the belt
@pytest.mark.parametrize("name", list_scenarios())
def test_nothing_ever_crosses_the_place_of_a_new_station(name, seed):
    e = Engine(replace(load_scenario(name, np.random.default_rng(seed)), ships=()))
    site = e.add_site("New", e.find_place())
    others = [i for i in range(len(e.bodies)) if i != site]
    for t in np.linspace(0, 200_000, 4001):
        pos = e.bodies.state(float(t), None)[0]
        gap = np.linalg.norm(pos[others] - pos[site], axis=1) - e.bodies.keep_out_radius[others]
        assert gap.min() > ZONE_RADIUS


def test_there_is_no_place_in_a_small_world():
    e = Engine(load_scenario("base", np.random.default_rng(1), world_scale=1.0))
    assert e.find_place() is None


def test_only_a_founder_goes_to_a_site_and_opens_it():
    e = Engine(replace(load_scenario("base", np.random.default_rng(1)), ships=()))
    station, = e.harbors
    site = e.add_site("New", e.find_place())
    hauler = e.build(station, "hauler")
    with pytest.raises(ValueError):
        e.estimate_trip(hauler, site, 0.4)
    assert e.open_site(hauler) is None and site not in e.harbors


# --- the decision and the trip -------------------------------------------------------------------


def test_a_station_founds_another_by_itself_and_pays_for_it(monkeypatch):
    model = alone(monkeypatch)
    first, = model.stations.values()
    want(first, "founder")
    before = first.warehouse.energy
    step_until(model, lambda: first.production.works, 3)
    first.warehouse.energy, energy = 0.0, first.warehouse.energy  # it builds nothing else
    product = model.settings.stations.costs["founder"]
    collector = model.settings.stations.costs["collector"]  # the materials for one go to the new station
    assert first.warehouse.stock == pytest.approx([50 - product.metal - collector.metal, 50 - product.silicate - collector.silicate])
    assert before - energy >= product.energy + model.settings.stations.founding_energy
    site = first.production.works[0].site
    assert model.engine.bodies.bodies[site].kind == "site"

    step_until(model, lambda: founder_of(model) is not None, 60)
    founder = founder_of(model)
    step_until(model, lambda: founder.state == State.TO_PLACE, 60)
    step_until(model, lambda: founder.state == State.OPENING)
    at = model.engine.bodies.state(float(model.engine.tick), site)[0][0]
    assert model.engine.ships.pos[founder.ship] == pytest.approx(at, abs=0.5)
    step_until(model, lambda: len(model.stations) == 2, model.settings.stations.unfolding + 5)

    second = model.stations["MegaStation-2"]
    assert second.body == site in model.engine.harbors
    assert second.warehouse.stock == pytest.approx([collector.metal, collector.silicate])
    assert second.warehouse.energy > model.settings.stations.founding_energy
    assert model.engine.ships.status[founder.ship] == ShipStatus.FOUNDED and founder.ship not in model.ships
    assert second.name in model.network.bridges


@pytest.mark.parametrize("shared", [True, False])
def test_a_new_station_can_always_build_its_first_collectors(monkeypatch, shared):
    """Even if the founder arrives without energy, and whoever comes first wants to recharge."""
    model = alone(monkeypatch, changes={"ring.shared": shared, "stations.founding_energy": 0, "stations.founding_collectors": 2})
    first, = model.stations.values()
    if not shared:
        step_until(model, lambda: first.production.built["collector"] == 1, 100)  # it comes first here too
    before = first.warehouse.stock.copy()
    want(first, "founder")
    step_until(model, lambda: founder_of(model) is not None, 200)
    costs = model.settings.stations.costs
    assert (before - first.warehouse.stock).sum() >= sum(c.metal + c.silicate for c in (costs.founder, costs.collector, costs.collector))
    first.production.step = lambda: None  # it builds nothing else
    founder = founder_of(model)
    step_until(model, lambda: founder.state == State.OPENING)
    model.engine.ships.energy[founder.ship] = 0.0
    step_until(model, lambda: len(model.stations) == 2, model.settings.stations.unfolding + 5)
    second = model.stations["MegaStation-2"]
    assert second.warehouse.stock == pytest.approx([2 * costs.collector.metal, 2 * costs.collector.silicate])
    step_until(model, lambda: second.production.built["collector"] == 1, 100)
    assert second.production.built.total() == 1 and not second.production.starting


def test_with_its_own_energy_only_a_station_starts_from_a_collector(monkeypatch):
    model = alone(monkeypatch, stations=2, changes={"ring.shared": False})
    station, _ = model.stations.values()
    quiet(model, station)
    station.warehouse.stock[:], station.warehouse.energy = 0.0, 3.0
    want(station, "miner")
    hauler = model.engine.build(station.body, "hauler", energy=1.0, bay=0)
    for _ in range(20):
        model.step()
        model.environment.recharge(hauler)
    _, needed, _ = station.production.cost("collector")
    assert station.production.goal == "collector" and station.warehouse.energy == pytest.approx(needed)
    model.engine.world.abandon(hauler)
    station.harbor.release(hauler)
    station.warehouse.stock[:] = 1.0, 3.0  # just enough, and no reserve of energy
    step_until(model, lambda: station.production.works, 30)
    assert station.warehouse.energy == pytest.approx(0) and not station.production.starting


def test_a_station_thinks_of_it_only_when_its_queue_is_long(monkeypatch):
    model = alone(monkeypatch, changes={"stations.last_level": 1})
    station, = model.stations.values()
    station.terminals.crowd = model.settings.behaviour.station.founding_queue - 0.1
    assert station.production.responses()["founder"] == 0
    station.terminals.crowd = model.settings.behaviour.station.founding_queue
    assert station.production.responses()["founder"] > 0
    station.settings = load_settings("base", {"stations.last_level": 1, "stations.founding": False})
    assert station.production.responses()["founder"] == 0


def test_there_are_never_more_than_four(monkeypatch):
    model = alone(monkeypatch, stations=4)
    for s in model.stations.values():
        s.terminals.crowd = 10.0
        assert not s.founding.possible()


def test_the_others_hear_of_it_and_wait(monkeypatch):
    model = alone(monkeypatch, stations=2)
    first, second = model.stations.values()
    want(first, "founder")
    step_until(model, lambda: first.production.works, 3)
    quiet(model, first)
    want(second, "founder")
    heard = []
    for _ in range(3):
        model.step()
        heard += [m for m in model.delivered if m.sender == first.name and isinstance(decode(m.content), Found)]
    assert [m.receivers for m in heard] == [(second.name,)]
    assert second.production.goal is None and not second.founding.possible()


def test_the_place_of_a_lost_founder_is_used_again(monkeypatch):
    model = alone(monkeypatch)
    station, = model.stations.values()
    want(station, "founder")
    step_until(model, lambda: founder_of(model) is not None, 60)
    site, founder = next(iter(model.environment.founders.items()))
    n = len(model.engine.bodies)
    model.ships.pop(founder).remove()  # as when a ship leaves the world
    assert not station.founding.possible()  # too soon
    station.founding.last = -model.settings.behaviour.station.founding_pause
    assert station.founding.possible()
    assert station.founding.keep_place() == site and len(model.engine.bodies) == n


def test_ships_go_to_a_new_station_only_after_news_of_it(monkeypatch):
    model = alone(monkeypatch)
    first, = model.stations.values()
    site = model.engine.add_site("MegaStation-2", model.engine.find_place())
    model.environment.names["MegaStation-2"] = site
    ship = model.engine.build(first.body, "hauler")
    model.add_ship(ship)
    model.environment.founders[site] = ship
    model.engine.world.open_site(site)
    model.environment.add_station(site, np.zeros(2), 10.0)
    hauler = model.ships[ship]
    assert hauler.stations_by_wait() == [first.body]
    hauler.hear(Need("MegaStation-2", 1.0, 1.0, 0, 2, model.engine.tick))
    assert set(hauler.stations_by_wait()) == {first.body, site}


# --- what the browser hears ----------------------------------------------------------------------


def test_the_browser_sees_the_new_station_appear():
    s = Session()
    known = [b["kind"] for b in s.init()["bodies"]]
    station, = s.model.stations.values()
    s.engine.world.tick = s.model.settings.behaviour.station.first_build
    station.warehouse.stock[:], station.warehouse.energy = 50.0, 400.0
    want(station, "founder")
    s.command({"command": "speed", "value": 20})
    messages = []
    while len(s.model.stations) == 1:
        messages += s.advance()
        assert s.engine.tick < FOUNDER
    for _ in range(5):
        messages += s.advance()
    json.dumps(messages, allow_nan=False)
    new = [m for m in messages if m["type"] == "body"]
    assert [(m["id"], m["body"]["kind"]) for m in new] == [(len(known), "site"), (len(known), "station")]
    opening = [x[SHIP_FIELDS.index("opening")] for m in messages if m["type"] == "snapshot"
               for x in m["ships"] if x[-1] == "opening"]
    assert 0 <= opening[0] < 0.2 and opening[-1] > 0.8 and opening == sorted(opening)
    assert "founder" in {what for m in messages if m["type"] == "snapshot" for x in m["stations"] for what, _ in x["works"]}
    assert any(m["type"] == "event" and m["kind"] == "founded" for m in messages)
    assert s.init()["bodies"][-1] == new[-1]["body"]
    rows = s.stats(0)["rows"]
    assert len(rows[0][-1]) == 1 and len(rows[-1][-1]) == 2
    assert all(len(x) == len(STATION_HISTORY) for x in rows[-1][-1])

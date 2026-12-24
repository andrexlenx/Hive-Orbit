from collections import Counter
from dataclasses import replace

import numpy as np
import pytest

from hive_orbit.physics import Engine, load_scenario
from hive_orbit.physics.places.swarm import APPROACH_HEIGHT
from hive_orbit.physics.ships import ShipStatus


def engine(slot_count=None):
    scenario = load_scenario("base", np.random.default_rng(1))
    ring = replace(scenario.ring, slot_count=slot_count or scenario.ring.slot_count)
    return Engine(replace(scenario, ships=(), ring=ring))


def station(e):
    return e.bodies.index["MegaStation"]


def installed_collector(e, slot=0):
    i = e.build(station(e), "collector")
    trip = e.go_to_slot(i, slot, 0.8)
    while e.ships.status[i] != ShipStatus.INSTALLED:
        e.step()
    return i, trip


def test_the_bay_builds_one_ship_at_a_time():
    e = engine()
    i = e.build(station(e), "collector")
    assert e.ships.status[i] == ShipStatus.DOCKED
    assert e.build(station(e), "collector") is None
    assert [x.kind for x in e.step()] == ["built"]
    e.go_to_slot(i, 0, 0.8)
    assert e.build(station(e), "collector") is None  # still inside
    for _ in range(40):
        e.step()
    assert e.build(station(e), "collector") is not None


def test_a_slot_is_held_from_the_departure():
    e = engine()
    first = e.build(station(e), "collector")
    old = e.estimate_slot(first, 5, 0.8)
    assert 5 in e.ring.free()
    assert e.start(old) and 5 not in e.ring.free()
    for _ in range(40):
        e.step()
    second = e.build(station(e), "collector")
    assert e.estimate_slot(second, 5, 0.8) is None
    assert e.go_to_slot(first, 9, 0.8)  # a change of mind frees the first slot
    assert 5 in e.ring.free() and 9 not in e.ring.free()


def test_of_two_estimates_for_a_slot_only_the_first_departure_counts():
    e = engine()
    a = e.build(station(e), "collector")
    e.go_to_slot(a, 3, 0.8)
    for _ in range(40):
        e.step()
    b = e.build(station(e), "collector")
    plan_a, plan_b = e.estimate_slot(a, 7, 0.8), e.estimate_slot(b, 7, 0.8)
    assert e.start(plan_b) and e.start(plan_a) is None
    assert e.ring.slots[3] == a and e.ring.slots[7] == b


def test_a_collector_that_stops_gives_its_slot_back():
    e = engine()
    i = e.build(station(e), "collector")
    e.go_to_slot(i, 5, 0.8)
    for _ in range(60):
        e.step()
    e.ships.energy[i] = 0.0
    while e.ships.status[i] != ShipStatus.DERELICT:
        e.step()
    assert len(e.ring.free()) == len(e.ring.slots)


def test_only_collectors_go_to_the_ring():
    e = engine()
    i = e.add_parked_ship("hauler", station(e))
    with pytest.raises(ValueError, match="collectors"):
        e.estimate_slot(i, 0, 0.8)


def test_a_collector_reaches_its_slot_and_stays_there_for_good():
    e = engine()
    i, trip = installed_collector(e, slot=30)
    spent = e.ships.energy_capacity[i] - e.ships.energy[i]
    assert spent == pytest.approx(trip.energy, rel=0.05)
    for _ in range(300):
        e.step()
        star = e.bodies.state(float(e.tick), e.ring.parent)[0][0]
        d = e.ships.pos[i] - star
        assert np.linalg.norm(d) == pytest.approx(e.ring.radius)
        nose = np.array([np.cos(e.ships.heading[i]), np.sin(e.ships.heading[i])])
        assert nose @ d / e.ring.radius == pytest.approx(-1)  # panels towards the star
    assert e.go_to_slot(i, 31, 0.8) is None


def test_the_panels_open_slowly_and_then_gather_energy():
    e = engine()
    i, _ = installed_collector(e)
    p = e.scenario.parameters
    assert e.power() < p.collector_power / 10
    kinds = [x.kind for _ in range(p.opening_ticks + 50) for x in e.step()]
    assert kinds.count("opened") == 1 and e.ships.opening[i] == 1
    assert e.power() == pytest.approx(p.isolated_yield * p.collector_power)
    before = e.harvested
    for _ in range(10):
        e.step()
    assert e.harvested - before == pytest.approx(10 * e.power())


def test_collectors_side_by_side_gather_more():
    e = engine()
    for k, slot in enumerate((5, 6, 7, 20)):
        i = e.add_ship("collector", np.array([100.0, 10.0 * k]), np.zeros(2))
        e.ring.slots[slot] = i
        e.ships.status[i], e.ships.opening[i] = ShipStatus.INSTALLED, 1.0
    e.ring.slots[8] = e.add_ship("collector", np.array([-100.0, 0.0]), np.zeros(2))  # still on its way: it does not count
    one = e.scenario.parameters.collector_power
    assert e.power() == pytest.approx((0.85 + 1 + 0.85 + 0.7) * one)


def test_a_whole_ring_fills_without_contacts():
    """Always the slot that costs less, built as fast as the bay allows."""
    e, seen, flights = engine(slot_count=24), Counter(), {}
    while seen["installed"] < 24:
        assert e.tick < 6000
        if len(e.ships) < 24:
            i = e.build(station(e), "collector")
            if i is not None:
                flights[i] = None
        for i in [i for i, t in flights.items() if t is None and e.tick % 5 == 0]:
            plans = [t for s in e.ring.free()[:3] if (t := e.estimate_slot(i, s, 0.8))]
            flights[i] = e.start(min(plans, key=lambda t: t.energy)) if plans else None
        seen.update(x.kind for x in e.step())
        for i, t in e.trips.items():
            if not t.guided[e.tick - t.start]:
                star = e.bodies.state(float(e.tick), e.ring.parent)[0][0]
                assert np.linalg.norm(e.ships.pos[i] - star) > e.ring.radius + APPROACH_HEIGHT - 0.2
    assert set(seen) <= {"built", "installed", "opened"}
    assert sorted(e.ring.slots) == list(range(24))

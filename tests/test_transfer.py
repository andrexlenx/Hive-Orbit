"""Haulers that collect the cargo of a miner without leaving the asteroid."""
from dataclasses import replace

import numpy as np
import pytest

from hive_orbit.physics import Engine, load_scenario
from hive_orbit.physics.ships import ShipStatus
from hive_orbit.physics.space.geometry import polar


def engine(world_scale=None):
    return Engine(replace(load_scenario("base", np.random.default_rng(1), world_scale), ships=()))


def asteroids(e, sites=1):
    return [i for i, b in enumerate(e.scenario.bodies) if b.kind == "asteroid" and e.sites(i) == sites]


def fly(e, i):
    """The events of the whole trip of a ship."""
    events = []
    while i in e.trips:
        events += e.step()
    return events


def distance(e, a, b):
    return np.linalg.norm(e.ships.pos[a] - e.ships.pos[b])


@pytest.mark.parametrize("world_scale", [1, 8])
def test_a_hauler_collects_the_cargo_where_there_is_one_mining_site(world_scale):
    e = engine(world_scale)
    rock, other = asteroids(e)[:2]
    miner, hauler = e.add_parked_ship("miner", rock), e.add_parked_ship("hauler", other)
    e.ships.mass[miner] += 1.5
    trip = e.meet(hauler, miner, 0.6)
    events = fly(e, hauler)
    assert [x.kind for x in events] == ["meeting"] and events[0].data == {"other": miner}
    assert e.ships.energy_capacity[hauler] - e.ships.energy[hauler] == pytest.approx(trip.energy, rel=0.05)

    # behind the miner, nose to tail
    nose = polar(1.0, e.ships.heading[miner])
    behind = e.ships.pos[miner] - e.ships.pos[hauler]
    assert behind / np.linalg.norm(behind) @ nose > 0.99
    assert 1.3 <= distance(e, hauler, miner) < 1.6

    assert e.exchange(hauler, miner, 0.0, 1.5)
    assert e.cargo(miner) == pytest.approx(0) and e.cargo(hauler) == pytest.approx(1.5)
    kinds = [x.kind for _ in range(200) for x in e.step()]
    assert kinds == ["transfer"] and e.ships.status[miner] == ShipStatus.PARKED
    assert e.ships.opening[miner] == 1  # it never stopped digging
    assert e.go_to(hauler, other, 0.6) is not None
    assert "contact" not in [x.kind for x in fly(e, hauler)]


def test_a_hauler_that_waits_at_the_asteroid_takes_no_site():
    e = engine()
    rock, other = asteroids(e)[:2]
    hauler = e.add_parked_ship("hauler", rock, angle=2.0)
    miner = e.add_parked_ship("miner", other)
    assert e.go_to(miner, rock, 0.6) is not None
    fly(e, miner)
    second = e.add_parked_ship("miner", other)
    assert e.estimate_trip(second, rock, 0.6) is None  # the site belongs to the miner
    assert e.estimate_trip(e.add_parked_ship("hauler", other), rock, 0.6) is not None
    assert e.meet(hauler, miner, 0.6) is not None
    assert [x.kind for x in fly(e, hauler)] == ["meeting"]


def test_one_hauler_at_a_time():
    e = engine()
    rock, a, b = asteroids(e)[:3]
    miner, first, second = (e.add_parked_ship(h, r) for h, r in (("miner", rock), ("hauler", a), ("hauler", b)))
    plans = [e.estimate_meeting(i, miner, 0.6) for i in (first, second)]
    assert e.start(plans[0]) is not None and e.start(plans[1]) is None
    assert e.estimate_meeting(second, miner, 0.6) is None


def test_with_no_room_behind_it_stops_on_top():
    e = engine()
    rock, other = asteroids(e, sites=3)[:2]
    miner, hauler = e.add_parked_ship("miner", rock), e.add_parked_ship("hauler", other)
    third = e.add_parked_ship("hauler", rock)
    e.ships.offset[third] = e.ships.offset[miner] - polar(2.2, e.ships.nose[miner])
    e.meet(hauler, miner, 0.6)
    assert [x.kind for x in fly(e, hauler)] == ["meeting"]
    assert distance(e, hauler, miner) < 0.1 and distance(e, hauler, third) > 1.3
    assert e.exchange(hauler, miner, 0.0, 0.0)
    e.go_to(hauler, other, 0.6)
    events = [x for x in fly(e, hauler) if x.kind == "contact" and miner in (x.ship, x.data.get("other"))]
    assert not events


def test_a_miner_can_leave_from_under_a_hauler():
    e = engine()
    rock, other = asteroids(e)[:2]
    miner, hauler = e.add_parked_ship("miner", rock), e.add_parked_ship("hauler", other)
    e.meet(hauler, miner, 0.6)
    fly(e, hauler)
    assert e.go_to(miner, other, 0.6) is not None
    assert not e.exchange(hauler, miner, 0.0, 0.0)  # too late
    assert [x.kind for x in fly(e, miner)] == ["arrival"]
    assert e.ships.partner[hauler] == -1 and e.ships.status[hauler] == ShipStatus.PARKED


def test_a_hauler_is_told_when_the_miner_leaves_before_it_arrives():
    e = engine()
    rock, other, away = asteroids(e)[:3]
    miner, hauler = e.add_parked_ship("miner", rock), e.add_parked_ship("hauler", other)
    e.meet(hauler, miner, 0.6)
    for _ in range(30):
        e.step()
    assert e.go_to(miner, away, 0.6) is not None
    assert [(x.kind, x.ship, x.data) for x in e.step()] == [("partner_left", hauler, {"other": miner})]
    assert e.estimate_trip(hauler, other, 0.6) is not None  # it can change its mind
    kinds = [x.kind for x in fly(e, hauler) if x.ship == hauler]
    assert kinds == ["arrival"] and e.ships.body[hauler] == rock and e.ships.partner[hauler] == -1


def test_energy_for_a_miner_that_cannot_leave():
    e = engine()
    rock, other = asteroids(e)[:2]
    miner, hauler = e.add_parked_ship("miner", rock), e.add_parked_ship("hauler", other)
    e.ships.energy[miner] = 0.0
    e.meet(hauler, miner, 0.6)
    fly(e, hauler)
    before = e.ships.energy[hauler]
    assert not e.exchange(hauler, miner, 0.0, 0.1)  # it has no cargo
    assert e.exchange(hauler, miner, 2.0, 0.0)
    assert e.ships.energy[miner] == pytest.approx(2 * e.scenario.parameters.transfer_efficiency)
    assert e.ships.energy[hauler] == pytest.approx(before - 2) and e.ships.status[miner] == ShipStatus.PARKED


def test_digging_unloading_and_recharging():
    e = engine()
    rock, station = asteroids(e)[0], e.bodies.index["MegaStation"]
    miner, hauler = e.add_parked_ship("miner", rock), e.add_parked_ship("hauler", rock)
    energy = e.ships.energy[miner]
    assert e.dig(miner, 1.5, 0.6)
    assert e.cargo(miner) == pytest.approx(1.5) and e.ships.energy[miner] == pytest.approx(energy - 0.6)
    assert not e.dig(miner, 1.0, 0.1)  # no room
    assert not e.dig(miner, 0.1, energy)  # no energy
    assert not e.dig(hauler, 0.1, 0.1)  # it does not touch the ground
    assert not e.unload(miner, 1.0) and not e.recharge(miner, 0.1)  # only at a terminal

    docked = e.build(station, "hauler", energy=2.0)
    assert e.ships.energy[docked] == 2.0
    e.ships.mass[docked] += 1.0
    assert e.unload(docked, 0.4) and e.cargo(docked) == pytest.approx(0.6)
    assert not e.unload(docked, 0.7)
    assert e.recharge(docked, 3.0) and e.ships.energy[docked] == 5.0
    assert not e.recharge(docked, 100.0) and not e.dig(docked, 0.1, 0.1)

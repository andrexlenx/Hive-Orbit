from dataclasses import replace

import numpy as np
import pytest

from hive_orbit.physics import Engine, load_scenario
from hive_orbit.physics.scenario import list_scenarios
from hive_orbit.physics.ships import ShipStatus

PLENTY = 1e9


def engine(name, seed=1):
    return Engine(replace(load_scenario(name, np.random.default_rng(seed)), ships=()))


def asteroids(e):
    return [i for i, b in enumerate(e.scenario.bodies) if b.kind == "asteroid"]


@pytest.mark.parametrize(("name", "pace", "mass"), [
    ("base", 0.8, 1.0), ("base", 0.3, 3.0), ("planetary", 0.8, 1.0), ("planetary", 0.4, 3.0),
])
def test_every_trip_arrives_and_stays_out_of_forbidden_zones(name, pace, mass):
    e, rng = engine(name), np.random.default_rng(11)
    station, rocks = e.bodies.index["MegaStation"], asteroids(e)
    zone, trips = e.bodies.keep_out_radius, []
    starts = rng.permutation(rocks)[:60].tolist()
    for rock in starts:
        e.add_parked_ship("hauler", rock, rng.uniform(0, 2 * np.pi))
    for i, rock in enumerate(starts):
        to_station = rng.random() < 0.5 and len(trips) < 40
        e.ships.mass[i], e.ships.energy[i] = mass, PLENTY
        gap = np.linalg.norm(e.bodies.state(0.0)[0] - e.ships.pos[i], axis=1) - zone - e.ships.radius[i]
        target = station if to_station else int(rng.choice(rocks))
        if gap.min() < 0.2 or target == rock:
            continue  # this berth is already inside another asteroid
        trip = e.go_to(i, target, pace)
        if trip is not None:  # None: another asteroid covers the target, or its places are taken
            trips.append(trip)
    assert len(trips) >= 40
    while e.trips:
        flying = list(e.trips)
        assert not {x.kind for x in e.step() if x.ship in flying} - {"arrival", "contact"}
        d = np.linalg.norm(e.ships.pos[flying][:, None] - e.bodies.state(float(e.tick))[0], axis=-1)
        # pushed aside by another ship, one may graze an asteroid but not enter it
        assert np.all(d > zone + e.ships.radius[flying][:, None] - 1e-6)
    for t in trips:
        assert e.ships.status[t.ship] == ShipStatus.PARKED and e.ships.body[t.ship] == t.target
        assert np.allclose(e.ships.offset[t.ship], t.offset, atol=1.0) or t.target == station
    extra = [(PLENTY - e.ships.energy[t.ship]) / t.energy - 1 for t in trips]
    assert np.median(np.abs(extra)) < 0.01


def test_going_slowly_takes_longer_and_costs_less():
    e = engine("base")
    i = e.add_parked_ship("hauler", e.bodies.index["MegaStation"])
    fast, slow = (e.estimate_trip(i, asteroids(e)[5], pace) for pace in (0.8, 0.2))
    assert slow.duration > 1.5 * fast.duration
    assert slow.energy < 0.7 * fast.energy
    assert e.ships.status[i] == ShipStatus.PARKED and not e.trips  # asking moves nothing


def test_a_ship_in_flight_can_change_its_mind():
    e = engine("base")
    i, (a, b) = e.add_parked_ship("miner", e.bodies.index["MegaStation"]), asteroids(e)[3:5]
    e.go_to(i, a, 0.8)
    for _ in range(150):
        e.step()
    second = e.go_to(i, b, 0.8)
    while e.tick < second.arrival:
        events = e.step()
    assert [(x.kind, x.ship) for x in events] == [("arrival", i)]
    assert e.ships.body[i] == b


def test_parked_ships_move_with_their_body():
    e = engine("planetary")
    s = e.bodies.index["MegaStation"]
    i = e.add_parked_ship("hauler", s)
    offset = e.ships.offset[i].copy()
    for _ in range(500):
        e.step()
    assert np.allclose(e.ships.pos[i] - e.bodies.state(500.0, s)[0][0], offset)


@pytest.mark.parametrize(("target", "pace"), [("Earth", 0.5), ("MegaStation", 0.0), ("MegaStation", 1.1)])
def test_invalid_trips(target, pace):
    e = engine("planetary")
    e.add_parked_ship("hauler", asteroids(e)[0], 0.0)
    with pytest.raises(ValueError):
        e.go_to(0, e.bodies.index[target], pace)

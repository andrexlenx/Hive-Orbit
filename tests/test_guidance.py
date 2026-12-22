import numpy as np
import pytest

from physics import Engine, load_scenario
from physics.scenario import list_scenarios
from physics.ships import ShipStatus

PLENTY = 1e9


def engine(name, seed=1):
    return Engine(load_scenario(name, np.random.default_rng(seed)))


def asteroids(e):
    return [i for i, b in enumerate(e.scenario.bodies) if b.kind == "asteroid"]


@pytest.mark.parametrize(("name", "pace", "mass"), [
    ("base", 0.8, 1.0), ("base", 0.3, 3.0), ("planetary", 0.8, 1.0), ("planetary", 0.4, 3.0),
])
def test_every_trip_arrives_and_stays_out_of_forbidden_zones(name, pace, mass):
    e, rng = engine(name), np.random.default_rng(11)
    station, rocks = e.bodies.index["MegaStation"], asteroids(e)
    zone, trips = e.bodies.keep_out_radius, []
    while len(trips) < 100:
        rock = int(rng.choice(rocks))
        origin, target = (station, rock) if rng.random() < 0.5 else (rock, station)
        i = e.add_parked_ship("hauler", origin, rng.uniform(0, 2 * np.pi))
        e.ships.mass[i], e.ships.energy[i] = mass, PLENTY
        gap = np.linalg.norm(e.bodies.state(0.0)[0] - e.ships.pos[i], axis=1) - zone - e.ships.radius[i]
        if gap.min() < 0.2:
            continue  # this berth is already inside another asteroid
        trip = e.go_to(i, target, pace)
        if trip is not None:  # None: another asteroid covers the target
            trips.append(trip)
    assert len(e.ships) - len(trips) < 25
    while e.trips:
        flying = list(e.trips)
        assert all(x.kind == "arrival" for x in e.step() if x.ship in flying)
        d = np.linalg.norm(e.ships.pos[flying][:, None] - e.bodies.state(float(e.tick))[0], axis=-1)
        assert np.all(d > zone + e.ships.radius[flying][:, None])
    for t in trips:
        assert e.ships.status[t.ship] == ShipStatus.PARKED and e.ships.body[t.ship] == t.target
        assert np.allclose(e.ships.offset[t.ship], t.offset, atol=0.02)
        assert PLENTY - e.ships.energy[t.ship] == pytest.approx(t.energy, rel=0.02)


def test_going_slowly_takes_longer_and_costs_less():
    e = engine("base")
    i = e.add_parked_ship("hauler", e.bodies.index["MegaStation"], 0.0)
    fast, slow = (e.estimate_trip(i, asteroids(e)[5], pace) for pace in (0.8, 0.2))
    assert slow.duration > 1.5 * fast.duration
    assert slow.energy < 0.7 * fast.energy
    assert e.ships.status[i] == ShipStatus.PARKED and not e.trips  # asking moves nothing


def test_a_ship_in_flight_can_change_its_mind():
    e = engine("base")
    i, (a, b) = e.add_parked_ship("miner", e.bodies.index["MegaStation"], 0.0), asteroids(e)[3:5]
    e.go_to(i, a, 0.8)
    for _ in range(100):
        e.step()
    second = e.go_to(i, b, 0.8)
    while e.tick < second.arrival:
        events = e.step()
    assert [(x.kind, x.ship) for x in events] == [("arrival", i)]
    assert e.ships.body[i] == b


def test_without_energy_the_ship_coasts():
    e = engine("base")
    i = e.add_parked_ship("hauler", e.bodies.index["MegaStation"], 0.0)
    e.ships.energy[i] = 0.3
    assert e.go_to(i, asteroids(e)[5], 0.8).energy > 0.3
    events = [x for _ in range(400) for x in e.step() if x.ship == i]
    assert [x.kind for x in events] == ["out_of_energy"]
    assert e.ships.energy[i] == 0 and i not in e.trips and not e.ships.thrust[i].any()
    assert e.ships.status[i] == ShipStatus.IN_FLIGHT


def test_parked_ships_move_with_their_body():
    e = engine("planetary")
    s = e.bodies.index["MegaStation"]
    i = e.add_parked_ship("hauler", s, 1.0)
    offset = e.ships.offset[i].copy()
    for _ in range(500):
        e.step()
    assert np.allclose(e.ships.pos[i] - e.bodies.state(500.0, s)[0][0], offset)


@pytest.mark.parametrize(("target", "pace"), [("Earth", 0.5), ("MegaStation", 0.0), ("MegaStation", 1.1)])
def test_invalid_trips(target, pace):
    e = engine("planetary")
    with pytest.raises(ValueError):
        e.go_to(0, e.bodies.index[target], pace)

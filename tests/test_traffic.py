from dataclasses import replace

import numpy as np
import pytest

from hive_orbit.physics import Engine, load_scenario
from hive_orbit.physics.flight.traffic import separate
from hive_orbit.physics.ships import ShipStatus

PLENTY = 1e9


def engine(name="base", seed=1, world_scale=None):
    return Engine(replace(load_scenario(name, np.random.default_rng(seed), world_scale), ships=()))


def asteroids(e):
    return [i for i, b in enumerate(e.scenario.bodies) if b.kind == "asteroid"]


def closest_pair(e):
    p = e.ships.pos[e.ships.status != ShipStatus.LOST]
    d = np.linalg.norm(p[:, None] - p[None], axis=-1)
    return d[np.triu_indices(len(p), 1)].min()


def hit(p0, p1, v, mass=(1.0, 1.0), movable=(True, True)):
    p1, v = np.array(p1, float), np.array(v, float)
    contacts = separate(np.array(p0, float), p1, v, np.array(mass), np.array([0.65, 0.65]),
                        np.array(movable), np.array([-1, -1]))
    return p1, v, contacts


def test_fast_ships_do_not_pass_through_each_other():
    """In one tick they would swap sides without ever overlapping at its end."""
    p, v, contacts = hit([[0, 0], [6, 0]], [[8, 0], [-2, 0]], [[8, 0], [-8, 0]])
    assert len(contacts) == 1 and contacts[0].speed == pytest.approx(16)
    assert p[1, 0] - p[0, 0] == pytest.approx(1.3)
    assert np.allclose(v, 0)


def test_contact_conserves_momentum_and_respects_what_cannot_move():
    _, v, _ = hit([[0, 0], [2, 0.3]], [[1.5, 0], [2, 0.3]], [[1.5, 0], [0, 0]], mass=(3.0, 1.0))
    assert np.allclose(3 * v[0] + v[1], [4.5, 0])
    p, v, _ = hit([[0, 0], [2, 0]], [[1.5, 0], [2, 0]], [[1.5, 0], [0, 0]], movable=(True, False))
    assert np.allclose(p, [[0.7, 0], [2, 0]]) and np.allclose(v, 0)


def test_ships_that_pass_clear_are_left_alone():
    p, v, contacts = hit([[0, 0], [6, 2]], [[8, 0], [-2, 2]], [[8, 0], [-8, 0]])
    assert not contacts and np.allclose(p, [[8, 0], [-2, 2]]) and np.allclose(v, [[8, 0], [-8, 0]])


@pytest.mark.parametrize("world_scale", [1, 8])
def test_crowded_space_without_contacts_between_ships(world_scale):
    """Without avoidance the same traffic causes dozens of them."""
    e, rng = engine(world_scale=world_scale), np.random.default_rng(3)
    rocks = rng.permutation(asteroids(e)).tolist()
    for k, rock in enumerate(rocks[:60]):
        i = e.add_parked_ship("hauler", rock, k)
        e.ships.energy[i] = PLENTY
    contacts = []
    for _ in range(1200):
        for i in range(len(e.ships)):
            if i not in e.trips and (e.tick + i) % 25 == 0:
                e.go_to(i, int(rng.choice(rocks)), 0.8)
        contacts += [x for x in e.step() if x.kind == "contact" and "other" in x.data]
    # few, and slower than ships usually cross: an empty hauler is fast
    assert len(contacts) <= 3 and all(x.data["speed"] < 1.0 for x in contacts)


@pytest.mark.parametrize(("name", "seed", "level"), [("base", 1, 1), ("planetary", 2, 1), ("base", 1, 2), ("planetary", 2, 3)])
def test_forty_ships_are_served_without_blocks(name, seed, level):
    e, rng = engine(name), np.random.default_rng(seed)
    station = e.bodies.index["MegaStation"]
    assert all(e.upgrade(station) for _ in range(level - 1))
    terminals = range(len(e.harbors[station].terminals))
    assert len(terminals) == 2 * level
    ids, served, waiting = [], {}, []
    for rock in rng.permutation(asteroids(e))[:40].tolist():
        i = e.add_parked_ship("hauler", rock, rng.uniform(0, 6))
        e.ships.mass[i], e.ships.energy[i] = rng.uniform(1, 3), PLENTY
        ids.append(i)
    rocks = asteroids(e)
    while len(served) < 40:
        assert e.tick < 6000, f"only {len(served)} served"
        for i in ids:
            if i in e.trips or (e.tick + i) % 10:
                continue
            if i in served and e.ships.status[i] == ShipStatus.DOCKED and e.tick >= served[i] + 60:
                e.go_to(i, int(rng.choice(rocks)), 0.8)
            elif i not in served and e.ships.body[i] != station:
                e.go_to(i, station, 0.8)
        for i in [i for i in waiting if i in e.queue(station)]:
            if any(e.dock(i, k) for k in terminals):
                waiting.remove(i)
        for x in e.step():
            assert x.kind in ("arrival", "docking", "contact", "upgraded")
            if x.kind == "arrival" and e.ships.body[x.ship] == station:
                waiting.append(x.ship)
            if x.kind == "docking":
                served[x.ship] = e.tick
        assert (e.ships.status == ShipStatus.DOCKED).sum() <= len(terminals)
        assert closest_pair(e) > 1.29


def test_a_terminal_serves_one_ship_at_a_time():
    e = engine()
    station = e.bodies.index["MegaStation"]
    a, b = (e.add_parked_ship("hauler", station) for _ in range(2))
    assert e.dock(a, 0) is not None
    assert e.dock(b, 0) is None and e.dock(a, 1) is None
    while a in e.trips:
        e.step()
    assert e.ships.status[a] == ShipStatus.DOCKED and np.allclose(e.ships.offset[a], [0, 1.85])
    assert np.cos(e.ships.heading[a] + np.pi / 2) > 0.99  # nose first: it points down, into the upper terminal
    assert e.dock(b, 0) is None
    assert e.go_to(a, asteroids(e)[4], 0.8) is not None
    while e.dock(b, 0) is None:  # possible again as soon as the lane is clear
        e.step()
        assert e.tick < 1000


@pytest.mark.parametrize("name", ["base", "planetary"])
def test_ships_without_enough_energy_stop_in_orbit(name):
    e, rng = engine(name), np.random.default_rng(4)
    rocks, short = asteroids(e), []
    for rock in rng.permutation(rocks)[:50].tolist():
        i = e.add_parked_ship("hauler", rock, rng.uniform(0, 6))
        e.ships.mass[i], e.ships.energy[i] = rng.uniform(1, 3), PLENTY
        trip = e.go_to(i, int(rng.choice(rocks)), 0.6)
        if trip is not None:
            e.ships.energy[i] = trip.energy * rng.uniform(0.1, 0.9)
            short.append(i)
    events = [x for _ in range(3000) for x in e.step()]
    assert not [x for x in events if x.kind in ("left_world", "impact")]
    assert {x.ship for x in events if x.kind == "derelict"} == set(short)
    assert np.all(e.ships.energy[short] > 0)


def test_recovery_of_a_derelict():
    e = engine()
    p = e.scenario.parameters
    station = e.bodies.index["MegaStation"]
    x = np.array([[0.0, 85.0 * e.scenario.world_scale]])
    lost = e.add_ship("miner", x[0], e.bodies.circular_velocity(x, 0.0)[0])
    e.ships.mass[lost], e.ships.energy[lost], e.ships.status[lost] = 3.0, 0.0, ShipStatus.DERELICT
    helper, other = (e.add_parked_ship("hauler", station) for _ in range(2))
    trip = e.meet(helper, lost, 0.4)
    assert e.estimate_meeting(other, lost, 0.4) is None  # one helper is enough
    assert not e.exchange(helper, lost, 1.0, 1.0)  # still far away
    events = [ev for _ in range(trip.duration) for ev in e.step()]
    assert [ev.kind for ev in events] == ["meeting"]
    for _ in range(50):
        e.step()
    assert np.linalg.norm(e.ships.pos[helper] - e.ships.pos[lost]) == pytest.approx(1.7, abs=0.1)

    before = e.ships.energy[helper]
    assert not e.exchange(helper, lost, before + 1, 1.0) and not e.exchange(helper, lost, 1.0, 5.0)
    assert e.exchange(helper, lost, 2.0, 1.5)
    assert e.ships.energy[helper] == pytest.approx(before - 2)
    assert e.ships.energy[lost] == pytest.approx(2 * p.transfer_efficiency)
    assert (e.cargo(helper), e.cargo(lost)) == pytest.approx((1.5, 0.5))
    assert e.go_to(lost, station, 0.4) and e.go_to(helper, station, 0.4)
    while e.trips:
        assert all(ev.kind in ("exchange", "arrival") for ev in e.step())
    assert e.ships.body[lost] == e.ships.body[helper] == station


def test_a_ship_leaves_an_asteroid_without_going_through_the_ones_that_wait_there():
    """It would end up stuck between them and the asteroid, and burn its battery there."""
    e = engine()
    rock, *others = asteroids(e)
    size = e.bodies.radius[rock]
    crowd = [e.add_parked_ship("hauler", rock, k * 3.0 / size) for k in range(-2, 3)]
    ship, over = crowd[2], 0
    for target in others[:40]:
        trip = e.estimate_trip(ship, target, 0.6)
        if trip is None:
            continue
        ticks = np.arange(trip.duration + 1.0)
        for other in crowd[:2] + crowd[3:]:
            there = e.bodies.attached(e.ships.offset[other], ticks, rock)[0]
            assert np.linalg.norm(trip.pos - there, axis=1).min() > 1.9
        over += trip.guided[0]
    assert over >= 5  # some climb first, and fly over the others

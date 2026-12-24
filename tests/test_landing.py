"""Miners that come down on the asteroids, dig and leave."""
import json
from dataclasses import replace

import numpy as np
import pytest

from hive_orbit.physics import Engine, load_scenario
from hive_orbit.physics.flight.motion import LEGS_OUT
from hive_orbit.physics.ships import ShipStatus


def engine(name="base", seed=1, world_scale=None):
    return Engine(replace(load_scenario(name, np.random.default_rng(seed), world_scale), ships=()))


def asteroids(e):
    return [i for i, b in enumerate(e.scenario.bodies) if b.kind == "asteroid"]


def seen_from(e, body, point):
    """A point in the frame of a body."""
    d = point - e.bodies.state(float(e.tick), body)[0][0]
    a = -float(e.bodies.facing(float(e.tick), body)[0])
    return np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]) @ d


def altitude(e, body, point):
    """How far a point is from the surface, along the direction of the centre."""
    p = seen_from(e, body, point)
    return np.linalg.norm(p) - e.world.ground.height(body, np.arctan2(p[1], p[0]))


def ahead(e, i, distance):
    return e.ships.pos[i] + distance * np.array([np.cos(e.ships.heading[i]), np.sin(e.ships.heading[i])])


def fly(e, i):
    while i in e.trips:
        e.step()


@pytest.mark.parametrize("world_scale", [None, 1.0])
def test_the_drill_of_a_landed_miner_reaches_the_rock(world_scale):
    e = engine(world_scale=world_scale)
    limit = 0.12 if world_scale is None else 0.4  # a rock smaller than the ship is never flat
    for rock in asteroids(e)[:20]:
        i = e.add_parked_ship("miner", rock, angle=float(rock))
        for _ in range(20):
            e.step()
        assert abs(altitude(e, rock, ahead(e, i, 0.55))) < limit
        assert altitude(e, rock, e.ships.pos[i]) > 0.3


def test_a_miner_lands_digs_and_leaves():
    e = engine()
    a, b = asteroids(e)[3:5]
    i = e.add_parked_ship("miner", a)
    trip = e.go_to(i, b, 0.6)
    assert trip.guided[0] and trip.guided[-1] and not trip.assisted.any()
    seen, energy = [], e.ships.energy[i]
    while i in e.trips:
        events = e.step()
        assert altitude(e, b, e.ships.pos[i]) > 0.3
        seen.append(e.ships.opening[i])
        assert not [x for x in events if x.kind == "contact"]
    assert [x.kind for x in events] == ["arrival"]
    # legs out while near the ground, all folded on the way, the drill still inside at touchdown
    assert min(seen) == 0 and seen[-2] == pytest.approx(LEGS_OUT)
    assert energy - e.ships.energy[i] == pytest.approx(trip.energy, rel=0.05)
    assert abs(altitude(e, b, ahead(e, i, 0.55))) < 0.12

    place = seen_from(e, b, e.ships.pos[i])
    for _ in range(300):
        e.step()
    assert e.ships.opening[i] == 1
    assert np.allclose(seen_from(e, b, e.ships.pos[i]), place)  # it turns with the asteroid
    assert e.go_to(i, a, 0.6) is not None


def test_haulers_stay_above_the_ground():
    e = engine()
    a, b = asteroids(e)[3:5]
    i = e.add_parked_ship("hauler", a)
    assert not e.go_to(i, b, 0.6).guided.any()
    fly(e, i)
    assert e.ships.status[i] == ShipStatus.PARKED and e.ships.opening[i] == 0
    assert np.linalg.norm(seen_from(e, b, e.ships.pos[i])) > e.bodies.radius[b] + e.ships.radius[i]


def test_a_ship_above_a_landed_one_would_block_its_way():
    e = engine()
    rock = max(asteroids(e), key=lambda k: e.bodies.radius[k])
    other = asteroids(e)[0]
    first = e.add_parked_ship("miner", rock)
    ships = [e.add_parked_ship(hull, other, 2.0 * k) for k, hull in enumerate(("miner", "hauler"))]
    for i in ships:
        assert e.go_to(i, rock, 0.6) is not None
    for i in ships:
        fly(e, i)
    places = np.array([seen_from(e, rock, e.ships.pos[i]) for i in (first, *ships)])
    directions = places / np.linalg.norm(places, axis=1, keepdims=True)
    gaps = np.linalg.norm(directions[:, None] - directions, axis=-1)[np.triu_indices(3, 1)]
    assert gaps.min() * np.linalg.norm(places, axis=1).min() >= 2 * e.ships.radius[first]


def test_an_empty_battery_does_not_stop_a_landing_halfway():
    e = engine()
    a, b = asteroids(e)[3:5]
    i = e.add_parked_ship("miner", a)
    trip = e.go_to(i, b, 0.6)
    while not trip.guided[e.tick - trip.start] or e.tick - trip.start < trip.duration / 2:
        e.step()
    e.ships.energy[i] = 0.0
    fly(e, i)
    assert e.ships.status[i] == ShipStatus.PARKED and e.ships.energy[i] == 0


def test_the_ground_is_the_one_of_the_drawings():
    from art import make_outlines
    written = json.loads(make_outlines.OUT.read_text(encoding="utf-8"))
    sizes = (make_outlines.ROOT / "web" / "src" / "sprites.ts").read_text(encoding="utf-8")
    for name, (file, size) in make_outlines.DRAWINGS.items():
        assert f'file: "{file}", size: {size} ' in sizes
        assert np.allclose(written[name], make_outlines.outline(file, size), atol=1e-3)
        assert 0.3 < min(written[name]) and max(written[name]) <= 1

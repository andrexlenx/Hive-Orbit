from dataclasses import replace

import numpy as np
import pytest

from hive_orbit.physics import Engine, load_scenario
from hive_orbit.physics.scenario import InitialShip, Orbit
from hive_orbit.physics.ships import ShipStatus
from hive_orbit.settings import list_scenarios


def engine(name, seed=1, world_scale=None):
    return Engine(load_scenario(name, np.random.default_rng(seed), world_scale))


def with_orbiting(name, *ships, world_scale=None):
    """In the scenarios all the ships start at the station: here some haulers orbit a body, and come first.
    Each one is the name of the body and the orbit, at world scale 1."""
    s = load_scenario(name, np.random.default_rng(1), world_scale)
    orbiting = tuple(InitialShip("hauler", parent, orbit.scaled(s.world_scale)) for parent, orbit in ships)
    return Engine(replace(s, ships=orbiting + s.ships))


@pytest.mark.parametrize("name", list_scenarios())
def test_same_seed_same_state(name):
    a, b = engine(name), engine(name)
    for _ in range(300):
        a.step(), b.step()
    assert a.ships.pos.tobytes() == b.ships.pos.tobytes()
    assert a.bodies.state(300.0)[0].tobytes() == b.bodies.state(300.0)[0].tobytes()


@pytest.mark.parametrize("name", list_scenarios())
def test_world_scale_enlarges_the_world_but_not_its_timing(name):
    """Same motion, k times larger, around ships and stations of unchanged size."""
    k, base = 8.0, 6.0
    a = 0.3 * engine(name, world_scale=base).scenario.boundary / base  # inside the belt: contacts depend on the size of a ship
    ships = [("Sun", Orbit(a, 0.2, 0.5, m0)) for m0 in (3.0, 0.0)]
    small, large = (with_orbiting(name, *ships, world_scale=x) for x in (base, base * k))
    push = [0.05 * small.scenario.hulls["hauler"].thrust, 0.0]
    small.ships.thrust[0] = push
    large.ships.thrust[0] = np.multiply(push, k)
    for _ in range(300):
        small.step(), large.step()
    flying = small.ships.status == ShipStatus.IN_FLIGHT  # berths have a fixed size, like stations
    assert flying[:2].all()
    assert np.allclose(large.ships.pos[flying], k * small.ships.pos[flying], rtol=1e-9)
    assert np.allclose(large.bodies.state(300.0)[0], k * small.bodies.state(300.0)[0], rtol=1e-9)
    assert np.array_equal(large.ships.radius, small.ships.radius)
    stations = [b.kind == "station" for b in small.scenario.bodies]
    assert np.allclose(large.bodies.radius, small.bodies.radius * np.where(stations, 1, k))
    # energy = mass * delta-v * unit cost is unchanged as well
    p1, pk = small.scenario.parameters, large.scenario.parameters
    assert pk.energy_per_impulse * k == pytest.approx(p1.energy_per_impulse)
    assert pk.communication_radius == pytest.approx(k * p1.communication_radius)


@pytest.mark.parametrize("name", list_scenarios())
def test_ships_and_stations_are_small_next_to_celestial_bodies(name):
    s = engine(name).scenario
    ship = max(h.radius for h in s.hulls.values())
    station = max(b.radius for b in s.bodies if b.kind == "station")
    assert all(b.radius > 5 * ship for b in s.bodies if b.kind != "station")
    assert all(b.radius > 5 * station for b in s.bodies if b.kind in ("star", "planet") and b.mu > 5)


@pytest.mark.parametrize("k", [0, -1, float("nan"), float("inf")])
def test_invalid_world_scale(k):
    with pytest.raises(ValueError, match="world_scale"):
        engine("base", world_scale=k)


def test_base_scenario_timing():
    b = engine("base").bodies
    assert round(b.period(b.index["MegaStation"])) == 2396
    assert b.attractors.size == 1


def test_moon_and_station_follow_the_planet():
    e = engine("planetary")
    b, k = e.bodies, e.scenario.world_scale
    p, _ = b.state(np.linspace(0, 50_000, 400), [b.index[n] for n in ("Earth", "Moon", "MegaStation")])
    assert p.shape == (400, 3, 2)
    moon = np.linalg.norm(p[:, 1] - p[:, 0], axis=1) / k
    assert 14 * 0.97 - 1e-9 <= moon.min() and moon.max() <= 14 * 1.03 + 1e-9
    assert np.allclose(np.linalg.norm(p[:, 2] - p[:, 0], axis=1), 8.5 * k)


def test_absolute_velocity_of_a_moon():
    b = engine("planetary").bodies
    i, h = b.index["Ganymede"], 1e-2
    _, v = b.state(1234.0, i)
    dp = b.state(1234.0 + h, i)[0] - b.state(1234.0 - h, i)[0]
    assert np.allclose(dp / (2 * h), v, atol=1e-6)


def test_dominant_body():
    e = engine("planetary")
    b, k = e.bodies, e.scenario.world_scale
    p, _ = b.state(500.0)

    def near(name, d):
        return p[b.index[name]] + [d * k, 0.0]

    points = np.array([near("Earth", 6.0), near("Moon", 1.2), near("Jupiter", 80.0), [0.0, 420.0 * k]])
    assert [b.bodies[i].name for i in b.dominant(points, 500.0)] == ["Earth", "Moon", "Jupiter", "Sun"]


def test_ship_around_a_planet_stays_bound():
    """Mars moves by many radii, the ship follows it only through gravity."""
    e = with_orbiting("planetary", ("Mars", Orbit(8, 0.05, m0=1.0)))
    mars = e.bodies.index["Mars"]
    start = e.bodies.state(0.0, mars)[0][0]
    distances = []
    for _ in range(4000):
        e.step()
        distances.append(np.linalg.norm(e.ships.pos[0] - e.bodies.state(float(e.tick), mars)[0][0]))
    assert np.linalg.norm(e.bodies.state(4000.0, mars)[0][0] - start) > 30 * e.bodies.radius[mars]
    assert e.ships.status[0] == ShipStatus.IN_FLIGHT
    assert max(distances) < e.bodies.influence_radius[mars]


def test_circular_velocity_around_the_dominant_body():
    e = engine("planetary")
    k, jupiter = e.scenario.world_scale, e.bodies.index["Jupiter"]
    c, _ = e.bodies.state(0.0, jupiter)
    p = c + [[0.0, 20.0 * k]]
    i = e.add_ship("hauler", p[0], e.bodies.circular_velocity(p, 0.0)[0])
    for _ in range(2000):
        e.step()
        d = np.linalg.norm(e.ships.pos[i] - e.bodies.state(float(e.tick), jupiter)[0][0])
        assert 17 < d / k < 23


def test_impact_and_boundary_raise_one_event_each():
    e = engine("base", world_scale=1.0)
    i = e.add_ship("hauler", [12.0, 0.0], [-1.0, 0.0])
    j = e.add_ship("miner", [129.5, 0.0], [1.0, 0.0])
    events = [x for _ in range(20) for x in e.step()]
    assert [(x.kind, x.ship) for x in events] == [("left_world", j), ("impact", i)]
    assert events[1].data == {"body": "Sun"}
    still = e.ships.pos[i].copy()
    e.step()
    assert np.array_equal(e.ships.pos[i], still)


def test_constant_thrust():
    e = engine("base", world_scale=1.0)
    i = e.add_ship("hauler", [0.0, 125.0], [0.0, 0.0])
    e.ships.thrust[i] = [0.01, 0.0]
    for _ in range(10):
        e.step()
    assert e.ships.vel[i, 0] == pytest.approx(0.1, rel=1e-3)
    assert e.ships.heading[i] == pytest.approx(0.0)


def test_a_ship_beside_an_asteroid_turns_its_nose_to_it():
    e = engine("base")
    asteroid = next(i for i, b in enumerate(e.scenario.bodies) if b.kind == "asteroid")
    i = e.add_parked_ship("hauler", asteroid, angle=1.0)  # it cannot land: the nose points at the centre
    for _ in range(20):
        e.step()
    to_centre = e.bodies.state(float(e.tick), asteroid)[0][0] - e.ships.pos[i]
    nose = np.array([np.cos(e.ships.heading[i]), np.sin(e.ships.heading[i])])
    assert nose @ to_centre / np.linalg.norm(to_centre) == pytest.approx(1.0)

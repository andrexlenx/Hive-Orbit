import numpy as np
import pytest

from hive_orbit.physics import BodySystem
from hive_orbit.physics.flight.guidance import GRID, Ephemeris
from hive_orbit.physics.scenario import Body, Orbit
from hive_orbit.physics.space.integrator import advance
from hive_orbit.physics.space.orbits import eccentric_anomaly, mean_motion, relative_state

MU = 0.44


def sun():
    return Body("Sun", "star", 8.0, MU)


def test_kepler_equation_solved_for_every_eccentricity():
    m = np.linspace(-20, 20, 2001)
    for e in (0.0, 0.1, 0.5, 0.9, 0.97):
        ecc = eccentric_anomaly(m, e)
        residual = np.angle(np.exp(1j * (ecc - e * np.sin(ecc) - m)))
        assert np.abs(residual).max() < 1e-10


@pytest.mark.parametrize("e", [0.0, 0.3, 0.8])
@pytest.mark.parametrize("direction", [1, -1])
def test_analytic_velocity_is_the_derivative_of_position(e, direction):
    n = direction * mean_motion(MU, 50.0)
    t, h = np.linspace(0, 4000, 50), 1e-2
    _, v = relative_state(50.0, e, 0.7, 0.3, n, t)
    p1, _ = relative_state(50.0, e, 0.7, 0.3, n, t + h)
    p0, _ = relative_state(50.0, e, 0.7, 0.3, n, t - h)
    assert np.allclose((p1 - p0) / (2 * h), v, atol=1e-7)


@pytest.mark.parametrize("e", [0.0, 0.3])
def test_coasting_ship_follows_the_analytic_orbit(e):
    """The integrator and the closed form must describe the same orbit."""
    s = BodySystem([sun()])
    n = mean_motion(MU, 40.0)
    p, v = (x[None] for x in relative_state(40.0, e, 0.4, 0.0, n, 0.0))
    for t in range(2396):  # one period
        p, v = advance(s, p, v, np.zeros((1, 2)), float(t))
    expected, _ = relative_state(40.0, e, 0.4, 0.0, n, 2396.0)
    assert np.linalg.norm(p[0] - expected) < 0.01


def test_energy_conserved_over_20000_ticks():
    s = BodySystem([sun()])
    p, v = np.array([[24.0, 0.0]]), np.array([[0.0, np.sqrt(MU / 24 * 1.5)]])

    def energy():
        return 0.5 * np.sum(v**2) - MU / np.linalg.norm(p)

    e0, worst = energy(), 0.0
    for t in range(20_000):
        p, v = advance(s, p, v, np.zeros((1, 2)), float(t))
        worst = max(worst, abs(energy() / e0 - 1))
    assert worst < 1e-4


def test_scenario_mistakes_are_reported():
    o = Orbit(10.0)
    with pytest.raises(ValueError, match="unknown parent"):
        BodySystem([sun(), Body("A", "moon", 1.0, parent="B", orbit=o)])
    with pytest.raises(ValueError, match="has no mass"):
        BodySystem([sun(), Body("A", "moon", 1.0, parent="Sun", orbit=o),
                    Body("B", "moon", 1.0, parent="A", orbit=o)])
    with pytest.raises(ValueError, match="cycle"):
        BodySystem([Body("A", "moon", 1.0, 1.0, "B", o), Body("B", "moon", 1.0, 1.0, "A", o)])
    with pytest.raises(ValueError, match="same name"):
        BodySystem([sun(), sun()])
    with pytest.raises(ValueError, match="unknown kind"):
        Body("A", "comet", 1.0)


def test_states_read_from_the_table_are_those_of_the_orbits():
    s = BodySystem([sun(), Body("A", "planet", 1.0, 0.01, "Sun", Orbit(60.0, 0.3, 1.0, 2.0)),
                    Body("B", "moon", 0.2, parent="A", orbit=Orbit(5.0, 0.1))])
    rng = np.random.default_rng(1)
    # out of order, so that some of them take the place of others in the table
    for start in (0, 50_000, 300, 9_000, 50_000, 12_000):
        t = start + rng.integers(0, 8000, 40)
        for idx in (None, 2, [2, 0]):
            for found, expected in zip(s.state(t, idx), s._compute(t.astype(float), idx), strict=True):
                assert found.shape == expected.shape
                assert np.allclose(found, expected, rtol=0, atol=1e-9)
    s.state(7.0)[0][:] = 0.0  # a caller can change what it gets
    assert np.linalg.norm(s.state(7.0, 1)[0]) > 40


def test_positions_asked_in_any_order():
    s = BodySystem([sun(), Body("A", "asteroid", 1.0, parent="Sun", orbit=Orbit(60.0, 0.3))])
    e = Ephemeris(s)
    for start in (0, 100, 2000, 1990, 700, 30_000, 31_000):
        e.forget(start)
        for stop in (start, start + 2100, start + 5000):  # the last one is longer than any trip
            t = GRID * np.arange(start, stop + 1)
            assert np.allclose(e.positions(start, stop), s.state(t)[0], rtol=0, atol=1e-9)

import numpy as np
import pytest

from physics import BodySystem
from physics.integrator import advance
from physics.orbits import eccentric_anomaly, mean_motion, relative_state
from physics.scenario import Body, Orbit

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

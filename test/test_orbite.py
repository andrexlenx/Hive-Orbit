import numpy as np
import pytest

from fisica import SistemaCorpi
from fisica.integratore import avanza
from fisica.orbite import anomalia_eccentrica, moto_medio, stato_relativo
from fisica.scenario import Corpo, Orbita

MU = 0.44


def stella(**k):
    return Corpo("Stella", "stella", 8.0, MU, **k)


def test_keplero_risolto_per_ogni_eccentricita():
    m = np.linspace(-20, 20, 2001)
    for e in (0.0, 0.1, 0.5, 0.9, 0.97):
        ecc = anomalia_eccentrica(m, e)
        residuo = np.angle(np.exp(1j * (ecc - e * np.sin(ecc) - m)))
        assert np.abs(residuo).max() < 1e-10


@pytest.mark.parametrize("e", [0.0, 0.3, 0.8])
@pytest.mark.parametrize("verso", [1, -1])
def test_velocita_analitica_e_derivata_della_posizione(e, verso):
    n = verso * moto_medio(MU, 50.0)
    t, h = np.linspace(0, 4000, 50), 1e-2
    _, v = stato_relativo(50.0, e, 0.7, 0.3, n, t)
    p1, _ = stato_relativo(50.0, e, 0.7, 0.3, n, t + h)
    p0, _ = stato_relativo(50.0, e, 0.7, 0.3, n, t - h)
    assert np.allclose((p1 - p0) / (2 * h), v, atol=1e-7)


@pytest.mark.parametrize("e", [0.0, 0.3])
def test_nave_inerte_segue_l_orbita_analitica(e):
    """L'integratore e la formula chiusa devono descrivere la stessa orbita."""
    s = SistemaCorpi([stella()])
    n = moto_medio(MU, 40.0)
    p, v = (x[None] for x in stato_relativo(40.0, e, 0.4, 0.0, n, 0.0))
    for t in range(2396):  # un periodo
        p, v = avanza(s, p, v, np.zeros((1, 2)), float(t))
    atteso, _ = stato_relativo(40.0, e, 0.4, 0.0, n, 2396.0)
    assert np.linalg.norm(p[0] - atteso) < 0.01


def test_energia_conservata_in_20000_tick():
    s = SistemaCorpi([stella()])
    p, v = np.array([[24.0, 0.0]]), np.array([[0.0, np.sqrt(MU / 24 * 1.5)]])

    def energia():
        return 0.5 * np.sum(v**2) - MU / np.linalg.norm(p)

    e0, massimo = energia(), 0.0
    for t in range(20_000):
        p, v = avanza(s, p, v, np.zeros((1, 2)), float(t))
        massimo = max(massimo, abs(energia() / e0 - 1))
    assert massimo < 1e-4


def test_errori_di_scenario_segnalati():
    o = Orbita(10.0)
    with pytest.raises(ValueError, match="sconosciuto"):
        SistemaCorpi([stella(), Corpo("A", "luna", 1.0, genitore="B", orbita=o)])
    with pytest.raises(ValueError, match="non ha massa"):
        SistemaCorpi([stella(), Corpo("A", "luna", 1.0, genitore="Stella", orbita=o),
                      Corpo("B", "luna", 1.0, genitore="A", orbita=o)])
    with pytest.raises(ValueError, match="ciclo"):
        SistemaCorpi([Corpo("A", "luna", 1.0, 1.0, "B", o), Corpo("B", "luna", 1.0, 1.0, "A", o)])
    with pytest.raises(ValueError, match="stesso nome"):
        SistemaCorpi([stella(), stella()])

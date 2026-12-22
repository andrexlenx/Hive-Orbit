import numpy as np
import pytest

from fisica import Motore, carica_scenario
from fisica.navi import StatoNave
from fisica.scenario import elenco_scenari


def motore(nome, seed=1):
    return Motore(carica_scenario(nome, np.random.default_rng(seed)))


@pytest.mark.parametrize("nome", elenco_scenari())
def test_stesso_seed_stesso_stato(nome):
    a, b = motore(nome), motore(nome)
    for _ in range(300):
        a.avanza(), b.avanza()
    assert a.navi.pos.tobytes() == b.navi.pos.tobytes()
    assert a.corpi.stato(300.0)[0].tobytes() == b.corpi.stato(300.0)[0].tobytes()


def test_scale_dello_scenario_base():
    c = motore("base").corpi
    assert round(c.periodo(c.indice["MegaStation"])) == 2396
    assert c.attrattori.size == 1


def test_luna_e_stazione_seguono_il_pianeta():
    c = motore("planetario").corpi
    terra, luna, st = (c.indice[k] for k in ("Terra", "Luna", "MegaStation"))
    t = np.linspace(0, 50_000, 400)
    p, _ = c.stato(t, [terra, luna, st])
    assert p.shape == (400, 3, 2)
    d_luna = np.linalg.norm(p[:, 1] - p[:, 0], axis=1)
    assert 14 * 0.97 - 1e-9 <= d_luna.min() and d_luna.max() <= 14 * 1.03 + 1e-9
    assert np.allclose(np.linalg.norm(p[:, 2] - p[:, 0], axis=1), 8.5)


def test_velocita_assoluta_di_una_luna():
    c = motore("planetario").corpi
    i, h = c.indice["Ganimede"], 1e-2
    _, v = c.stato(1234.0, i)
    dp = c.stato(1234.0 + h, i)[0] - c.stato(1234.0 - h, i)[0]
    assert np.allclose(dp / (2 * h), v, atol=1e-7)


def test_corpo_dominante():
    c = motore("planetario").corpi
    p, _ = c.stato(500.0)
    vicino = lambda nome, d: p[c.indice[nome]] + [d, 0.0]  # noqa: E731
    punti = np.array([vicino("Terra", 6.0), vicino("Luna", 1.2), vicino("Giove", 80.0), [0.0, 420.0]])
    nomi = [c.corpi[i].nome for i in c.dominante(punti, 500.0)]
    assert nomi == ["Terra", "Luna", "Giove", "Stella"]


def test_nave_attorno_a_un_pianeta_resta_legata():
    """Marte si sposta di molti raggi, la nave la segue solo per gravità."""
    m = motore("planetario")
    marte = m.corpi.indice["Marte"]
    p0 = m.corpi.stato(0.0, marte)[0][0]
    distanze = []
    for _ in range(6000):
        m.avanza()
        distanze.append(np.linalg.norm(m.navi.pos[1] - m.corpi.stato(float(m.tick), marte)[0][0]))
    assert np.linalg.norm(m.corpi.stato(6000.0, marte)[0][0] - p0) > 100
    assert m.navi.stato[1] == StatoNave.IN_VOLO
    assert max(distanze) < m.corpi.raggio_influenza[marte]


def test_velocita_circolare_attorno_al_corpo_dominante():
    m = motore("planetario")
    giove = m.corpi.indice["Giove"]
    c, _ = m.corpi.stato(0.0, giove)
    p = c + [[0.0, 20.0]]
    i = m.aggiungi_nave("hauler", p[0], m.corpi.velocita_circolare(p, 0.0)[0])
    for _ in range(3000):
        m.avanza()
        d = np.linalg.norm(m.navi.pos[i] - m.corpi.stato(float(m.tick), giove)[0][0])
        assert 17 < d < 23


def test_impatto_e_uscita_generano_un_evento_solo():
    m = motore("base")
    i = m.aggiungi_nave("hauler", [12.0, 0.0], [-1.0, 0.0])
    j = m.aggiungi_nave("miner", [129.5, 0.0], [1.0, 0.0])
    eventi = [e for _ in range(20) for e in m.avanza()]
    assert [(e.tipo, e.nave) for e in eventi] == [("uscita", j), ("impatto", i)]
    assert eventi[1].dati == {"corpo": "Stella"}
    ferma = m.navi.pos[i].copy()
    m.avanza()
    assert np.array_equal(m.navi.pos[i], ferma)


def test_spinta_costante():
    m = motore("base")
    i = m.aggiungi_nave("hauler", [0.0, 125.0], [0.0, 0.0])
    m.navi.spinta[i] = [0.01, 0.0]
    for _ in range(10):
        m.avanza()
    assert m.navi.vel[i, 0] == pytest.approx(0.1, rel=1e-3)
    assert m.navi.angolo[i] == pytest.approx(0.0)

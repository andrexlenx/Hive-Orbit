"""Orbite kepleriane in forma chiusa, vettorizzate.

Un'orbita è descritta rispetto al corpo genitore da:
  a      semiasse maggiore
  e      eccentricità (0 = circolare)
  omega  angolo del periasse
  m0     anomalia media al tick 0
  n      moto medio con segno: positivo antiorario, negativo orario
"""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike, NDArray

Vettori = NDArray[np.float64]

_TOLLERANZA = 1e-13
_ITERAZIONI = 30


def moto_medio(mu: ArrayLike, a: ArrayLike) -> NDArray[np.float64]:
    """Terza legge di Keplero: radianti per tick."""
    return np.sqrt(np.asarray(mu, float) / np.asarray(a, float) ** 3)


def anomalia_eccentrica(m: ArrayLike, e: ArrayLike) -> NDArray[np.float64]:
    """Risolve E - e sin E = M con il metodo di Newton."""
    m, e = np.broadcast_arrays(np.asarray(m, float), np.asarray(e, float))
    m = np.remainder(m + np.pi, 2 * np.pi) - np.pi
    ecc = m + e * np.sin(m)
    for _ in range(_ITERAZIONI):
        passo = (ecc - e * np.sin(ecc) - m) / (1 - e * np.cos(ecc))
        ecc = ecc - passo
        if np.all(np.abs(passo) < _TOLLERANZA):
            break
    return ecc


def stato_relativo(
    a: ArrayLike, e: ArrayLike, omega: ArrayLike, m0: ArrayLike, n: ArrayLike, t: ArrayLike
) -> tuple[Vettori, Vettori]:
    """Posizione e velocità rispetto al genitore. L'ultimo asse è (x, y)."""
    a, e, omega, m0, n = (np.asarray(x, float) for x in (a, e, omega, m0, n))
    verso = np.where(n < 0, -1.0, 1.0)
    n_ass = np.abs(n)
    ecc = anomalia_eccentrica(m0 + n_ass * np.asarray(t, float), e)
    c, s = np.cos(ecc), np.sin(ecc)
    b = a * np.sqrt(1 - e**2)
    ritmo = n_ass / (1 - e * c)  # dE/dt

    x, y = a * (c - e), verso * b * s
    vx, vy = -a * s * ritmo, verso * b * c * ritmo

    co, so = np.cos(omega), np.sin(omega)
    pos = np.stack(np.broadcast_arrays(co * x - so * y, so * x + co * y), axis=-1)
    vel = np.stack(np.broadcast_arrays(co * vx - so * vy, so * vx + co * vy), axis=-1)
    return pos, vel

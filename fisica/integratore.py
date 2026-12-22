"""Velocity Verlet per le navi, con sottopassi dove la gravità cambia in fretta."""

from __future__ import annotations

import numpy as np

from .corpi import SistemaCorpi
from .orbite import Vettori

FRAZIONE_TEMPO = 0.05  # il passo resta sotto questa frazione del tempo dinamico
MAX_LIVELLO = 6  # al più 2**6 = 64 sottopassi per tick


def livelli(sistema: SistemaCorpi, p: Vettori, t: float, dt: float) -> np.ndarray:
    """Per ogni nave l'esponente k: userà 2**k sottopassi."""
    rapporto = dt / (FRAZIONE_TEMPO * sistema.tempo_dinamico(p, t))
    return np.clip(np.ceil(np.log2(np.maximum(rapporto, 1.0))), 0, MAX_LIVELLO).astype(int)


def avanza(
    sistema: SistemaCorpi, p: Vettori, v: Vettori, spinta: Vettori, t: float, dt: float = 1.0
) -> tuple[Vettori, Vettori]:
    """Porta le navi da t a t + dt. `spinta` è un'accelerazione costante nel tick."""
    p, v = p.copy(), v.copy()
    liv = livelli(sistema, p, t, dt)
    for k in np.unique(liv):
        s = np.flatnonzero(liv == k)
        n = 1 << int(k)
        h = dt / n
        ps, vs, ts = p[s], v[s], spinta[s]
        acc = sistema.gravita(ps, t) + ts
        for j in range(1, n + 1):
            vs = vs + 0.5 * h * acc
            ps = ps + h * vs
            acc = sistema.gravita(ps, t + j * h) + ts
            vs = vs + 0.5 * h * acc
        p[s], v[s] = ps, vs
    return p, v

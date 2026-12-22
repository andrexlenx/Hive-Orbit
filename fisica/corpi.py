"""Albero dei corpi celesti: posizioni analitiche, gravità, corpo dominante.

Ogni corpo orbita attorno al proprio genitore (luna -> pianeta -> stella). Le
posizioni sono esatte a qualunque tick, quindi si può chiedere dove sarà un
bersaglio nel futuro senza simulare. I corpi attirano le navi, ma non si
disturbano tra loro.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import ArrayLike, NDArray

from .orbite import Vettori, moto_medio, stato_relativo
from .scenario import Corpo


class SistemaCorpi:
    def __init__(self, corpi: Sequence[Corpo]) -> None:
        self.corpi = tuple(corpi)
        self.indice = {c.nome: i for i, c in enumerate(self.corpi)}
        if len(self.indice) != len(self.corpi):
            raise ValueError("due corpi hanno lo stesso nome")
        n = len(self.corpi)

        self.genitore = np.full(n, -1)
        for i, c in enumerate(self.corpi):
            if (c.genitore is None) != (c.orbita is None):
                raise ValueError(f"{c.nome}: genitore e orbita vanno indicati insieme")
            if c.genitore is not None:
                if c.genitore not in self.indice:
                    raise ValueError(f"{c.nome}: genitore sconosciuto {c.genitore!r}")
                self.genitore[i] = self.indice[c.genitore]

        self.profondita = np.array([self._profondita(i) for i in range(n)])
        self.mu = np.array([c.mu for c in self.corpi], float)
        self.raggio = np.array([c.raggio for c in self.corpi], float)
        self.raggio_vietato = np.array(
            [c.raggio if c.raggio_vietato is None else c.raggio_vietato for c in self.corpi], float
        )

        self._a = np.zeros(n)
        self._e = np.zeros(n)
        self._omega = np.zeros(n)
        self._m0 = np.zeros(n)
        self.moto_medio = np.zeros(n)
        self.raggio_influenza = np.full(n, np.inf)
        for i, c in enumerate(self.corpi):
            if c.orbita is None:
                continue
            mu_g = self.mu[self.genitore[i]]
            if mu_g <= 0:
                raise ValueError(f"{c.nome}: il genitore {c.genitore} non ha massa")
            o = c.orbita
            self._a[i], self._e[i], self._omega[i], self._m0[i] = o.a, o.e, o.omega, o.m0
            self.moto_medio[i] = o.verso * moto_medio(mu_g, o.a)
            # sfera di influenza di Laplace, al periasse; 0 se il corpo non ha massa
            self.raggio_influenza[i] = o.a * (1 - o.e) * (c.mu / mu_g) ** 0.4

        self.attrattori = np.flatnonzero(self.mu > 0)
        # dal più interno al più esterno nell'albero: il primo che contiene un punto vince
        self._per_dominanza = self.attrattori[
            np.argsort(-self.profondita[self.attrattori], kind="stable")
        ]

    def _profondita(self, i: int) -> int:
        d, visti = 0, {i}
        while self.genitore[i] >= 0:
            i = int(self.genitore[i])
            if i in visti:
                raise ValueError(f"ciclo di genitori che passa per {self.corpi[i].nome}")
            visti.add(i)
            d += 1
        return d

    def __len__(self) -> int:
        return len(self.corpi)

    def periodo(self, i: int) -> float:
        return float("inf") if self.moto_medio[i] == 0 else float(2 * np.pi / abs(self.moto_medio[i]))

    def stato(self, t: ArrayLike, idx: ArrayLike | None = None) -> tuple[Vettori, Vettori]:
        """Posizione e velocità assolute dei corpi `idx` (tutti se None) agli istanti `t`.

        Con t di forma S e k corpi il risultato ha forma S + (k, 2).
        """
        i = np.arange(len(self)) if idx is None else np.atleast_1d(np.asarray(idx, int))
        t = np.asarray(t, float)[..., None]
        pos = np.zeros(np.broadcast_shapes(t.shape, i.shape) + (2,))
        vel = np.zeros_like(pos)
        while True:
            attivi = np.flatnonzero(i >= 0)
            attivi = attivi[self.genitore[i[attivi]] >= 0]
            if attivi.size == 0:
                return pos, vel
            k = i[attivi]
            p, v = stato_relativo(self._a[k], self._e[k], self._omega[k], self._m0[k], self.moto_medio[k], t)
            pos[..., attivi, :] += p
            vel[..., attivi, :] += v
            i = np.where(i >= 0, self.genitore[i], -1)

    def gravita(self, p: Vettori, t: float) -> Vettori:
        """Accelerazione nei punti p (m, 2): somma di tutti i corpi con massa."""
        centri, _ = self.stato(t, self.attrattori)
        d = centri[None, :, :] - p[:, None, :]
        r2 = np.einsum("mkc,mkc->mk", d, d)
        return np.einsum("mk,mkc->mc", self.mu[self.attrattori] / (r2 * np.sqrt(r2)), d)

    def tempo_dinamico(self, p: Vettori, t: float) -> NDArray[np.float64]:
        """Tempo caratteristico più breve tra gli attrattori: quanto fitto integrare."""
        centri, _ = self.stato(t, self.attrattori)
        r = np.linalg.norm(centri[None, :, :] - p[:, None, :], axis=-1)
        r = np.maximum(r, self.raggio[self.attrattori])
        return np.sqrt(r**3 / self.mu[self.attrattori]).min(axis=1)

    def dominante(self, p: Vettori, t: float) -> NDArray[np.int64]:
        """Indice del corpo che domina la gravità in ciascun punto (sfera di influenza)."""
        centri, _ = self.stato(t, self._per_dominanza)
        r = np.linalg.norm(centri[None, :, :] - p[:, None, :], axis=-1)
        dentro = r <= self.raggio_influenza[self._per_dominanza]
        return self._per_dominanza[dentro.argmax(axis=1)]

    def velocita_circolare(self, p: Vettori, t: float) -> Vettori:
        """Velocità dell'orbita circolare antioraria attorno al corpo dominante."""
        dom = self.dominante(p, t)
        c, vc = self.stato(t)
        d = p - c[dom]
        r = np.linalg.norm(d, axis=1, keepdims=True)
        tang = np.stack([-d[:, 1], d[:, 0]], axis=1) / r
        return vc[dom] + tang * np.sqrt(self.mu[dom][:, None] / r)

"""Il motore: tiene il tick, i corpi e le navi, e fa avanzare il mondo."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .corpi import SistemaCorpi
from .integratore import avanza
from .navi import Navi, StatoNave
from .orbite import moto_medio, stato_relativo
from .scenario import Scenario


@dataclass(frozen=True)
class Evento:
    tick: int
    tipo: str
    nave: int
    dati: dict[str, Any] = field(default_factory=dict)


class Motore:
    def __init__(self, scenario: Scenario) -> None:
        self.scenario = scenario
        self.tick = 0
        self.corpi = SistemaCorpi(scenario.corpi)
        self.navi = Navi()
        for iniziale in scenario.navi:
            i = self.corpi.indice[iniziale.genitore]
            o = iniziale.orbita
            n = o.verso * moto_medio(self.corpi.mu[i], o.a)
            p, v = stato_relativo(o.a, o.e, o.omega, o.m0, n, 0.0)
            c, vc = self.corpi.stato(0.0, i)
            self.aggiungi_nave(iniziale.scafo, c[0] + p, vc[0] + v)

    def aggiungi_nave(self, scafo: str, pos: np.ndarray, vel: np.ndarray) -> int:
        s = self.scenario.scafi[scafo]
        return self.navi.aggiungi(scafo, np.asarray(pos, float), np.asarray(vel, float), s.massa_vuota, s.raggio)

    def avanza(self) -> list[Evento]:
        """Un tick: integra le navi in volo, poi controlla impatti e bordo."""
        navi = self.navi
        volo = np.flatnonzero(navi.stato == StatoNave.IN_VOLO)
        if volo.size:
            navi.pos[volo], navi.vel[volo] = avanza(
                self.corpi, navi.pos[volo], navi.vel[volo], navi.spinta[volo], float(self.tick)
            )
            in_spinta = volo[np.any(navi.spinta[volo] != 0, axis=1)]
            navi.angolo[in_spinta] = np.arctan2(navi.spinta[in_spinta, 1], navi.spinta[in_spinta, 0])
            inerti = volo[np.all(navi.spinta[volo] == 0, axis=1)]
            navi.angolo[inerti] = np.arctan2(navi.vel[inerti, 1], navi.vel[inerti, 0])
        self.tick += 1
        return self._perdite(volo) if volo.size else []

    def _perdite(self, volo: np.ndarray) -> list[Evento]:
        """Navi cadute su un corpo con massa o uscite dal bordo."""
        navi, a = self.navi, self.corpi.attrattori
        eventi = []
        centri, _ = self.corpi.stato(float(self.tick), a)
        d = np.linalg.norm(navi.pos[volo][:, None] - centri[None], axis=-1)
        urto = d < self.corpi.raggio[a]
        fuori = np.linalg.norm(navi.pos[volo], axis=1) > self.scenario.bordo
        for k in np.flatnonzero(urto.any(axis=1) | fuori):
            i = int(volo[k])
            navi.stato[i] = StatoNave.PERSA
            if urto[k].any():
                corpo = self.corpi.corpi[a[urto[k].argmax()]].nome
                eventi.append(Evento(self.tick, "impatto", i, {"corpo": corpo}))
            else:
                eventi.append(Evento(self.tick, "uscita", i))
        return eventi

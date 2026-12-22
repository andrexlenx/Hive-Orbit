"""Una simulazione in corso e i messaggi che la descrivono. Non sa nulla di rete."""

from __future__ import annotations

from typing import Any

import numpy as np

from fisica import Motore, carica_scenario
from fisica.orbite import moto_medio
from fisica.scenario import elenco_scenari

PROTOCOLLO = 1
VELOCITA = (1, 5, 20, 50)  # tick per snapshot
CAMPI_NAVE = ("id", "x", "y", "vx", "vy", "angolo", "stato")


class ComandoNonValido(ValueError):
    pass


class Sessione:
    def __init__(self, scenario: str = "base", seed: int = 1) -> None:
        self.in_pausa = False
        self.velocita = 1
        self._avvia(scenario, seed)

    def _avvia(self, scenario: str, seed: int) -> None:
        self.motore = Motore(carica_scenario(scenario, np.random.default_rng(seed)))
        self.scenario, self.seed = scenario, seed

    def init(self) -> dict[str, Any]:
        """Tutto ciò che non cambia: il client ricava da qui le posizioni dei corpi."""
        m, s = self.motore, self.motore.scenario
        corpi = []
        for i, c in enumerate(m.corpi.corpi):
            o = c.orbita
            corpi.append({
                "nome": c.nome, "tipo": c.tipo, "raggio": c.raggio,
                "raggioVietato": float(m.corpi.raggio_vietato[i]),
                "genitore": int(m.corpi.genitore[i]), "dati": c.dati,
                "orbita": None if o is None else {
                    "a": o.a, "e": o.e, "omega": o.omega, "m0": o.m0, "n": float(m.corpi.moto_medio[i])
                },
            })
        anello = None
        if s.anello:
            g = m.corpi.indice[s.anello.genitore]
            anello = {"genitore": g, "raggio": s.anello.raggio, "nSlot": s.anello.n_slot,
                      "n": float(moto_medio(m.corpi.mu[g], s.anello.raggio))}
        return {
            "tipo": "init", "protocollo": PROTOCOLLO, "nome": s.nome, "scenario": self.scenario,
            "scenari": elenco_scenari(), "velocitaPossibili": VELOCITA, "seed": self.seed,
            "bordo": s.bordo, "corpi": corpi, "anello": anello,
            "navi": [{"id": i, "scafo": k, "raggio": float(m.navi.raggio[i])}
                     for i, k in enumerate(m.navi.scafo)],
            "campiNave": CAMPI_NAVE,
        }

    def snapshot(self) -> dict[str, Any]:
        n = self.motore.navi
        righe = [
            [i, *(round(float(x), 5) for x in (*n.pos[i], *n.vel[i], n.angolo[i])), int(n.stato[i])]
            for i in range(len(n))
        ]
        return {"tipo": "snapshot", "tick": self.motore.tick, "inPausa": self.in_pausa,
                "velocita": self.velocita, "navi": righe}

    def passo(self) -> list[dict[str, Any]]:
        """Avanza di `velocita` tick. In pausa non produce messaggi."""
        if self.in_pausa:
            return []
        eventi = [e for _ in range(self.velocita) for e in self.motore.avanza()]
        messaggi: list[dict[str, Any]] = [
            {"tipo": "event", "tick": e.tick, "evento": e.tipo, "nave": e.nave, "dati": e.dati}
            for e in eventi
        ]
        return [*messaggi, self.snapshot()]

    def comando(self, d: Any) -> list[dict[str, Any]]:
        """Esegue un comando del browser e restituisce i messaggi per tutti i client."""
        if not isinstance(d, dict):
            raise ComandoNonValido("il comando deve essere un oggetto")
        match d.get("comando"):
            case "pausa" if isinstance(d.get("valore"), bool):
                self.in_pausa = d["valore"]
            case "velocita" if d.get("valore") in VELOCITA:
                self.velocita = int(d["valore"])
            case "riavvia":
                scenario, seed = d.get("scenario", self.scenario), d.get("seed", self.seed)
                if scenario not in elenco_scenari():
                    raise ComandoNonValido(f"scenario sconosciuto: {scenario!r}")
                if type(seed) is not int or not 0 <= seed < 2**32:
                    raise ComandoNonValido("il seed deve essere un intero tra 0 e 2^32 - 1")
                self._avvia(scenario, seed)
                return [self.init(), self.snapshot()]
            case _:
                raise ComandoNonValido(f"comando non valido: {d!r}")
        return [self.snapshot()]

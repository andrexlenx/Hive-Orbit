"""Scenario: tutto ciò che descrive un mondo, letto da un file JSON.

L'engine non contiene raggi, masse o nomi di corpi. Aggiungere un pianeta o una
luna significa aggiungere una voce a "corpi" con il suo "genitore".
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

CARTELLA_SCENARI = Path(__file__).resolve().parent.parent / "scenari"


@dataclass(frozen=True)
class Orbita:
    a: float
    e: float = 0.0
    omega: float = 0.0
    m0: float = 0.0
    verso: int = 1

    def __post_init__(self) -> None:
        if self.a <= 0:
            raise ValueError(f"semiasse maggiore non positivo: {self.a}")
        if not 0 <= self.e < 1:
            raise ValueError(f"eccentricità fuori da [0, 1): {self.e}")
        if self.verso not in (1, -1):
            raise ValueError(f"verso deve essere 1 o -1: {self.verso}")


@dataclass(frozen=True)
class Corpo:
    """Un corpo su orbita analitica: stella, pianeta, luna, asteroide o stazione."""

    nome: str
    tipo: str
    raggio: float
    mu: float = 0.0  # G per massa; 0 = non attira nessuno
    genitore: str | None = None
    orbita: Orbita | None = None
    raggio_vietato: float | None = None  # sotto questa distanza le rotte non passano
    dati: dict[str, Any] = field(default_factory=dict)  # colore, classe spettrale...


@dataclass(frozen=True)
class Scafo:
    raggio: float
    massa_vuota: float
    capienza: float
    spinta: float


@dataclass(frozen=True)
class NaveIniziale:
    scafo: str
    genitore: str
    orbita: Orbita


@dataclass(frozen=True)
class Anello:
    genitore: str
    raggio: float
    n_slot: int


@dataclass(frozen=True)
class Scenario:
    nome: str
    bordo: float
    corpi: tuple[Corpo, ...]
    scafi: dict[str, Scafo]
    navi: tuple[NaveIniziale, ...] = ()
    anello: Anello | None = None
    parametri: dict[str, float] = field(default_factory=dict)


def _orbita(d: dict[str, Any]) -> Orbita:
    return Orbita(**d)


def _fascia(d: dict[str, Any], rng: np.random.Generator) -> list[Corpo]:
    """Genera gli asteroidi di una fascia. I raggi seguono una legge di potenza."""
    n = int(d["n"])
    a0, a1 = d["a"]
    r0, r1 = d["raggio"]
    a = np.sqrt(rng.uniform(a0**2, a1**2, n))  # densità uniforme sull'area
    e = rng.uniform(0, d.get("e_max", 0.0), n)
    omega, m0 = rng.uniform(0, 2 * np.pi, (2, n))
    u = rng.uniform(0, 1, n)
    raggi = 1 / np.sqrt(1 / r0**2 + u * (1 / r1**2 - 1 / r0**2))
    nomi = list(d["classi"])
    pesi = np.array([d["classi"][k] for k in nomi], float)
    classi = rng.choice(nomi, n, p=pesi / pesi.sum())
    return [
        Corpo(
            nome=f"{d['prefisso']}-{i + 1:03d}",
            tipo="asteroide",
            raggio=float(raggi[i]),
            genitore=d["genitore"],
            orbita=Orbita(float(a[i]), float(e[i]), float(omega[i]), float(m0[i])),
            dati={"classe": str(classi[i]), "forma": int(rng.integers(1 << 31))},
        )
        for i in range(n)
    ]


def crea_scenario(d: dict[str, Any], rng: np.random.Generator) -> Scenario:
    corpi = []
    for c in d["corpi"]:
        c = dict(c)
        if c.get("orbita") is not None:
            c["orbita"] = _orbita(c["orbita"])
        corpi.append(Corpo(**c))
    for f in d.get("fasce", []):
        corpi.extend(_fascia(f, rng))
    return Scenario(
        nome=d["nome"],
        bordo=float(d["bordo"]),
        corpi=tuple(corpi),
        scafi={k: Scafo(**v) for k, v in d["scafi"].items()},
        navi=tuple(
            NaveIniziale(v["scafo"], v["genitore"], _orbita(v["orbita"])) for v in d.get("navi", [])
        ),
        anello=Anello(**d["anello"]) if d.get("anello") else None,
        parametri=dict(d.get("parametri", {})),
    )


def elenco_scenari() -> list[str]:
    return sorted(p.stem for p in CARTELLA_SCENARI.glob("*.json"))


def carica_scenario(nome: str, rng: np.random.Generator) -> Scenario:
    """Legge scenari/<nome>.json. Accetta solo i nomi in elenco."""
    if nome not in elenco_scenari():
        raise ValueError(f"scenario sconosciuto: {nome!r}")
    testo = (CARTELLA_SCENARI / f"{nome}.json").read_text(encoding="utf-8")
    return crea_scenario(json.loads(testo), rng)

"""Rigenera web/test/orbite.json: python -m test.genera_orbite_web"""

import json
from pathlib import Path

from fisica.scenario import elenco_scenari
from server.sessione import Sessione

DESTINAZIONE = Path(__file__).resolve().parent.parent / "web" / "test" / "orbite.json"


def casi() -> list[dict]:
    uscita = []
    for nome in elenco_scenari():
        s = Sessione(nome)
        istanti = [{"t": t, "pos": s.motore.corpi.stato(t)[0].tolist()} for t in (0.0, 0.5, 1234.25, 100_000.0)]
        uscita.append({"scenario": nome, "corpi": s.init()["corpi"], "istanti": istanti})
    return uscita


if __name__ == "__main__":
    DESTINAZIONE.write_text(json.dumps(casi()), encoding="utf-8")

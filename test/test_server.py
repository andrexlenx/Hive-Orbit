import json

import numpy as np
import pytest
from fastapi.testclient import TestClient

from server.app import crea_app
from server.sessione import ComandoNonValido, Sessione

from .genera_orbite_web import DESTINAZIONE, casi


def test_init_snapshot_e_comandi_via_websocket():
    with TestClient(crea_app()) as c, c.websocket_connect("/ws") as ws:
        init = ws.receive_json()
        assert init["tipo"] == "init" and init["scenario"] == "base"
        assert init["corpi"][init["corpi"][1]["genitore"]]["nome"] == "Stella"
        primo = ws.receive_json()
        assert primo["tipo"] == "snapshot" and len(primo["navi"][0]) == len(init["campiNave"])
        ws.send_text("non è json")
        while (m := ws.receive_json())["tipo"] != "errore":
            pass
        ws.send_json({"comando": "riavvia", "scenario": "planetario"})
        while (m := ws.receive_json())["tipo"] != "init":
            pass
        assert "Luna" in [k["nome"] for k in m["corpi"]]


def test_velocita_e_pausa():
    s = Sessione()
    s.comando({"comando": "velocita", "valore": 20})
    assert s.passo()[-1]["tick"] == 20
    s.comando({"comando": "pausa", "valore": True})
    assert s.passo() == []


@pytest.mark.parametrize("d", [
    None, {}, {"comando": "velocita", "valore": 7}, {"comando": "velocita", "valore": []},
    {"comando": "pausa", "valore": 1}, {"comando": "riavvia", "scenario": "../segreto"},
    {"comando": "riavvia", "seed": -1}, {"comando": "riavvia", "seed": True},
])
def test_comandi_non_validi(d):
    with pytest.raises(ComandoNonValido):
        Sessione().comando(d)


def test_orbite_di_riferimento_del_client_aggiornate():
    """Se fallisce: python -m test.genera_orbite_web"""
    salvati = json.loads(DESTINAZIONE.read_text(encoding="utf-8"))
    assert [c["scenario"] for c in salvati] == [c["scenario"] for c in casi()]
    for salvato, atteso in zip(salvati, casi()):
        for a, b in zip(salvato["istanti"], atteso["istanti"], strict=True):
            assert np.allclose(a["pos"], b["pos"], atol=1e-6)

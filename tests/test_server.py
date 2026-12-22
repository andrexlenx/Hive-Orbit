import json

import numpy as np
import pytest
from fastapi.testclient import TestClient

from server.app import create_app
from server.session import InvalidCommand, Session

from .generate_web_orbits import TARGET, cases


def receive(ws, kind):
    while (m := ws.receive_json())["type"] != kind:
        pass
    return m


def test_init_snapshot_and_commands_over_websocket():
    with TestClient(create_app()) as c, c.websocket_connect("/ws") as ws:
        init = ws.receive_json()
        assert init["type"] == "init" and init["scenario"] == "base"
        assert init["bodies"][init["bodies"][1]["parent"]]["name"] == "Sun"
        first = ws.receive_json()
        assert first["type"] == "snapshot" and len(first["ships"][0]) == len(init["shipFields"])
        ws.send_text("not json")
        assert receive(ws, "error")["code"] == "invalid_command"
        ws.send_json({"command": "restart", "scenario": "planetary"})
        assert "Moon" in [b["name"] for b in receive(ws, "init")["bodies"]]


def test_speed_and_pause():
    s = Session()
    s.command({"command": "speed", "value": 20})
    assert s.advance()[-1]["tick"] == 20
    s.command({"command": "pause", "value": True})
    assert s.advance() == []


def test_restart_keeps_the_world_scale_only_within_a_scenario():
    s = Session()
    default = s.init()["worldScale"]
    assert s.command({"command": "restart", "worldScale": 16})[0]["worldScale"] == 16
    assert s.command({"command": "restart", "seed": 2})[0]["worldScale"] == 16
    assert s.command({"command": "restart", "scenario": "planetary"})[0]["worldScale"] == default


@pytest.mark.parametrize(("d", "code"), [
    (None, "invalid_command"),
    ({}, "invalid_command"),
    ({"command": "speed", "value": 7}, "invalid_command"),
    ({"command": "speed", "value": []}, "invalid_command"),
    ({"command": "pause", "value": 1}, "invalid_command"),
    ({"command": "restart", "scenario": "../secret"}, "unknown_scenario"),
    ({"command": "restart", "seed": -1}, "invalid_seed"),
    ({"command": "restart", "seed": True}, "invalid_seed"),
    ({"command": "restart", "worldScale": 0}, "invalid_world_scale"),
    ({"command": "restart", "worldScale": "8"}, "invalid_world_scale"),
])
def test_invalid_commands(d, code):
    with pytest.raises(InvalidCommand) as error:
        Session().command(d)
    assert error.value.code == code


def test_reference_orbits_of_the_client_are_current():
    """If this fails: python -m tests.generate_web_orbits"""
    saved, expected = json.loads(TARGET.read_text(encoding="utf-8")), cases()
    assert [c["scenario"] for c in saved] == [c["scenario"] for c in expected]
    for s, e in zip(saved, expected, strict=True):
        for a, b in zip(s["times"], e["times"], strict=True):
            assert np.allclose(a["pos"], b["pos"], atol=1e-6)

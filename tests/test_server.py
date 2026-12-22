import json

import numpy as np
import pytest
from fastapi.testclient import TestClient

from physics.scenario import list_scenarios
from server.app import create_app
from server.session import SHIP_FIELDS, InvalidCommand, Session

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


@pytest.mark.parametrize("name", list_scenarios())
def test_ships_shuttle_without_losses(name):
    s = Session(name)
    s.command({"command": "speed", "value": 50})
    messages = [m for _ in range(100) for m in s.advance()]
    events = [m["kind"] for m in messages if m["type"] == "event"]
    assert events.count("arrival") > 20 and events.count("docking") > 20
    assert not {"impact", "left_world"} & set(events)
    for m in messages:
        if m["type"] == "snapshot":
            assert all(len(row) == len(SHIP_FIELDS) and 0 <= row[7] <= 1 for row in m["ships"])


def test_the_pilot_recovers_derelicts():
    s = Session(seed=2)
    s.command({"command": "speed", "value": 50})
    kinds = []
    while "exchange" not in kinds:
        kinds += [m["kind"] for m in s.advance() if m["type"] == "event"]
        assert s.engine.tick < 15000
    assert "derelict" in kinds and "meeting" in kinds


def test_a_new_client_receives_the_routes_under_way():
    s = Session()
    for _ in range(150):
        s.advance()
    routes = [m for m in s.hello() if m["type"] == "route"]
    assert {r["ship"] for r in routes} == set(s.engine.trips) != set()
    r = routes[0]
    assert r["points"][0][0] <= s.engine.tick < r["points"][-1][0] == r["arrival"]


def test_the_pilot_sends_collectors_to_the_ring():
    s = Session()
    s.command({"command": "speed", "value": 50})
    known = {ship["id"] for ship in s.init()["ships"]}
    kinds, slots = [], set()
    while "opened" not in kinds:
        assert s.engine.tick < 5000
        for m in s.advance():
            if m["type"] == "ship":
                assert m["hull"] == "collector" and m["id"] not in known
                known.add(m["id"])
            elif m["type"] == "snapshot":
                assert {row[0] for row in m["ships"]} <= known  # every ship is announced before it appears
            elif m["type"] == "route":
                slots.add(m["ringSlot"])
            elif m["type"] == "event":
                kinds.append(m["kind"])
    last = s.hello()
    snapshot = next(m for m in last if m["type"] == "snapshot")
    assert snapshot["power"] > 0 and snapshot["harvested"] > 0 and len(slots) > 1
    assert {ship["id"] for ship in last[0]["ships"]} == known


def test_restart_keeps_the_world_scale_only_within_a_scenario():
    s = Session()
    default = s.init()["worldScale"]
    assert s.command({"command": "restart", "worldScale": 16})[0]["worldScale"] == 16
    assert s.command({"command": "restart", "seed": 2})[0]["worldScale"] == 16
    assert s.command({"command": "restart", "scenario": "planetary"})[0]["worldScale"] == default


def test_a_scale_too_small_for_the_scenario_changes_nothing():
    s = Session("planetary")
    engine = s.engine
    with pytest.raises(InvalidCommand, match="invalid_world_scale"):
        s.command({"command": "restart", "worldScale": 1})
    assert s.engine is engine and s.init()["minWorldScale"] == 6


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

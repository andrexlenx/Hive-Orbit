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


def test_half_speed_advances_every_other_time():
    s = Session()
    assert 0.5 in s.init()["speeds"]
    assert s.command({"command": "speed", "value": 0.5})[0]["speed"] == 0.5
    ticks = [[m["tick"] for m in s.advance() if m["type"] == "snapshot"] for _ in range(6)]
    assert ticks == [[], [1], [], [2], [], [3]]


@pytest.fixture(scope="module")
def session():
    """A session that has run long enough for the first collectors, and all it has said."""
    s = Session()
    s.command({"command": "speed", "value": 50})
    return s, s.hello() + [m for _ in range(60) for m in s.advance()]


@pytest.mark.parametrize("name", list_scenarios())
def test_messages_are_plain_json(name):
    s = Session(name)
    s.command({"command": "speed", "value": 50})
    messages = s.hello() + [m for _ in range(10) for m in s.advance()]
    json.dumps(messages, allow_nan=False)
    for m in messages:
        if m["type"] == "snapshot":
            assert all(len(row) == len(SHIP_FIELDS) and 0 <= row[7] <= 1 for row in m["ships"])


def test_ships_are_announced_before_they_appear(session):
    s, messages = session
    known = {ship["id"] for ship in messages[0]["ships"]}
    start = len(known)
    for m in messages:
        if m["type"] == "ship":
            assert m["id"] not in known
            known.add(m["id"])
        elif m["type"] == "snapshot":
            assert {row[0] for row in m["ships"]} <= known
    assert len(known) > start and {ship["id"] for ship in s.init()["ships"]} == known


def test_the_browser_sees_the_ring_grow(session):
    _, messages = session
    kinds = {m["kind"] for m in messages if m["type"] == "event"}
    assert {"arrival", "docking", "transfer", "built", "installed", "opened"} <= kinds
    assert len({m["ringSlot"] for m in messages if m["type"] == "route"}) > 1
    last = messages[-1]
    assert last["power"] > 0 and last["harvested"] > 0 and [s["body"] for s in last["stations"]] == [1]


def test_the_browser_hears_the_agents(session):
    s, messages = session
    names = {a.name for a in s.model.ships.values()} | {"MegaStation"}
    heard = [m["message"] for m in messages if m["type"] == "message"]
    assert {"cfp", "propose", "inform"} <= {m["performative"] for m in heard}
    assert all({m["sender"], *m["receiver"]} <= names for m in heard)
    asteroids = {i for i, b in enumerate(messages[0]["bodies"]) if b["kind"] == "asteroid"}
    assert set() != {m["body"] for m in messages if m["type"] == "beacon"} <= asteroids


def test_faults_make_derelicts():
    s = Session(fault_rate=0.01)
    s.command({"command": "speed", "value": 50})
    kinds = set()
    while "derelict" not in kinds:
        assert s.engine.tick < 3000
        kinds |= {m["kind"] for m in s.advance() if m["type"] == "event"}


def test_a_new_client_receives_the_routes_under_way(session):
    s, _ = session
    routes = [m for m in s.hello() if m["type"] == "route"]
    assert {r["ship"] for r in routes} == set(s.engine.trips) != set()
    r = routes[0]
    assert r["points"][0][0] <= s.engine.tick < r["points"][-1][0] == r["arrival"]


def test_restart_keeps_the_world_scale_only_within_a_scenario():
    s = Session()
    default = s.init()["worldScale"]
    assert s.command({"command": "restart", "worldScale": 16})[0]["worldScale"] == 16
    assert s.command({"command": "restart", "seed": 2})[0]["worldScale"] == 16
    assert s.command({"command": "restart", "scenario": "planetary"})[0]["worldScale"] == default


def test_restart_changes_the_number_of_stations():
    s = Session()
    init, snapshot = s.command({"command": "restart", "stations": 3})[:2]
    stations = [i for i, b in enumerate(init["bodies"]) if b["kind"] == "station"]
    assert init["stations"] == 3 <= init["maxStations"] and [x["body"] for x in snapshot["stations"]] == stations
    assert s.command({"command": "restart", "seed": 2})[0]["stations"] == 3
    assert s.command({"command": "restart", "scenario": "planetary"})[0]["stations"] == 1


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
    ({"command": "restart", "stations": 0}, "invalid_stations"),
    ({"command": "restart", "stations": 99}, "invalid_stations"),
    ({"command": "restart", "stations": 2.0}, "invalid_stations"),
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

import io
import json
import zipfile

import numpy as np
import pytest
from fastapi.testclient import TestClient

from hive_orbit.server.app import create_app
from hive_orbit.server.lobby import Lobby
from hive_orbit.server.saves import Saves
from hive_orbit.server.session import HISTORY, SHIP_FIELDS, STATION_HISTORY, InvalidCommand, Session
from hive_orbit.server.session_file import read_session, write_session
from hive_orbit.server.setup import default_setup, read_setup
from hive_orbit.settings import list_scenarios
from hive_orbit.simulation import HiveOrbit
from hive_orbit.simulation.metrics import REPORTERS, STATION_COLUMNS

from .generate_web_orbits import TARGET, WORLDS, cases, worlds


def receive(ws, kind):
    while (m := ws.receive_json())["type"] != kind:
        pass
    return m


@pytest.fixture
def lobby(tmp_path):
    return Lobby(saves=Saves(tmp_path / "saves"))


def test_from_the_setup_page_to_the_simulation_and_back_over_websocket(lobby):
    with TestClient(create_app(lobby)) as c, c.websocket_connect("/ws") as ws:
        page = ws.receive_json()
        assert page["type"] == "setup" and [w["defaults"]["world"] for w in page["worlds"]] == list_scenarios()
        ws.send_text("not json")
        assert receive(ws, "error")["code"] == "invalid_command"
        ws.send_json({"command": "start", "setup": default_setup("planetary").to_dict()})
        init = ws.receive_json()
        assert init["type"] == "init" and "Moon" in [b["name"] for b in init["bodies"]]
        assert init["bodies"][init["bodies"][1]["parent"]]["name"] == "Sun"
        first = ws.receive_json()
        assert first["type"] == "snapshot" and len(first["ships"][0]) == len(init["shipFields"])
        with c.websocket_connect("/ws") as other:  # another page finds the simulation under way
            assert other.receive_json()["type"] == "init"
        ws.send_json({"command": "exit"})
        assert receive(ws, "setup")["setup"]["world"] == "planetary"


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
    s = Session(default_setup(name))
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
    for sign in ("beacon", "mark"):
        assert set() != {m["body"] for m in messages if m["type"] == sign} <= asteroids
    assert {m["body"] for m in s.hello() if m["type"] == "mark"} == set(s.model.environment.marks)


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


def test_the_ring_tells_who_built_each_collector(session):
    s, messages = session
    ring = s.ring()
    assert [None if x is None else x[0] for x in ring["slots"]] == [None if i < 0 else i for i in s.engine.ring.slots]
    held = [x for x in ring["slots"] if x]
    opened = {m["ship"]: m["tick"] for m in messages if m["type"] == "event" and m["kind"] == "installed"}
    assert held and all(builder == 1 and tick == opened.get(ship, -1) for ship, builder, tick in held)
    assert [m for m in messages if m["type"] == "ring"][-1] == ring


def test_the_statistics_arrive_row_by_row(session):
    s, messages = session
    rows = []
    for m in messages:
        if m["type"] == "stats":
            assert m["first"] == len(rows)
            rows += m["rows"]
    assert rows == s.stats(0)["rows"] and [r[0] for r in rows] == list(range(0, s.engine.tick + 1, 50))
    last = dict(zip(HISTORY, rows[-1], strict=False))
    assert last["mined_metal"] > last["delivered_metal"] > 0 and last["mined_silicate"] > last["delivered_silicate"] > 0
    station = dict(zip(STATION_HISTORY, rows[-1][-1][0], strict=True))
    built = [m for m in messages if m["type"] == "event" and m["kind"] == "built"]
    assert station["miners"] + station["haulers"] + station["collectors"] == len(built)


def test_a_simulation_starts_with_what_the_setup_asks():
    s = Session(default_setup(stations=2, slots=300, ships={"miner": 3, "hauler": 30},
                              stock={"metal": 40.0, "silicate": 50.0, "energy": 60.0}))
    hulls = [ship["hull"] for ship in s.init()["ships"]]
    assert (hulls.count("miner"), hulls.count("hauler")) == (3, 30)
    assert s.init()["ring"]["slotCount"] == 300 == len(s.ring()["slots"])
    assert [(x["metal"], x["silicate"], x["energy"]) for x in s.snapshot()["stations"]] == [(40, 50, 60)] * 2


def test_a_scenario_can_change_the_other_parameters(lobby):
    changes = {"asteroids.count": 30, "stations.founding": False, "mining.dig_cost": 0.4}
    sent = {**default_setup(name="Few").to_dict(), "settings": changes}
    lobby.command({"command": "save", "setup": sent})
    lobby.command({"command": "start", "setup": sent})
    settings = lobby.session.model.settings
    assert len(lobby.session.model.environment.asteroids) == 30 == settings.asteroids.count
    assert not settings.stations.founding
    kept = {"asteroids.count": 30, "stations.founding": False}  # the other one is the same as in the world
    assert lobby.session.init()["setup"]["settings"] == kept
    assert next(iter(lobby.saves.all().values())).settings == kept


def test_a_scenario_saved_without_settings_still_opens(lobby):
    old = default_setup(name="Old").to_dict()
    del old["settings"]
    lobby.saves.folder.mkdir(exist_ok=True)
    (lobby.saves.folder / "old.json").write_text(json.dumps(old))
    assert lobby.saves.all()["old"] == default_setup(name="Old")


@pytest.mark.parametrize("name", list_scenarios())
def test_the_default_setup_is_the_scenario_as_written(name):
    """The parameters of the page, left alone, change nothing."""
    s, model = Session(default_setup(name)), HiveOrbit(name)
    for _ in range(100):
        s.model.step(), model.step()
    assert np.array_equal(s.engine.ships.pos, model.engine.ships.pos)
    assert s.engine.scenario == model.engine.scenario


def test_the_page_shows_again_the_last_setup(lobby):
    setup = default_setup("planetary", name="Far", stations=2, seed=5).to_dict()
    assert lobby.command({"command": "start", "setup": setup})[0]["setup"] == setup
    assert lobby.advance() and lobby.command({"command": "exit"})[0]["setup"] == setup
    assert lobby.advance() == []


def test_saved_scenarios(lobby):
    def save(**changes):
        return lobby.command({"command": "save", "setup": default_setup(**changes).to_dict()})[0]["saves"]

    save(name="Large swarm", stations=4)
    saves = save(name="large, swarm!", seed=9)  # another name, that would give the same file
    assert [x["setup"]["name"] for x in saves] == ["Large swarm", "large, swarm!"] and len({x["id"] for x in saves}) == 2
    saves = save(name="Large swarm", stations=2)
    assert [x["setup"]["stations"] for x in saves] == [2, 1]
    (lobby.saves.folder / "broken.json").write_text("{")
    assert Lobby(saves=lobby.saves).hello()[0]["saves"] == saves
    assert lobby.command({"command": "delete", "id": saves[0]["id"]})[0]["saves"] == saves[1:]


@pytest.mark.parametrize("d", [
    None, {}, {"command": "speed", "value": 7}, {"command": "speed", "value": []}, {"command": "pause", "value": 1},
])
def test_invalid_commands(d):
    with pytest.raises(InvalidCommand, match="invalid_command"):
        Session().command(d)


@pytest.mark.parametrize("d", [
    None, {"command": "pause", "value": True}, {"command": "start"}, {"command": "start", "setup": []},
])
def test_invalid_commands_on_the_setup_page(lobby, d):
    with pytest.raises(InvalidCommand, match="invalid_command"):
        lobby.command(d)


@pytest.mark.parametrize("id", [None, [], "missing", "../scenarios/base"])
def test_only_saved_scenarios_can_be_deleted(lobby, id):
    with pytest.raises(InvalidCommand, match="unknown_scenario"):
        lobby.command({"command": "delete", "id": id})


@pytest.mark.parametrize(("changes", "code"), [
    ({"name": 3}, "invalid_name"),
    ({"name": "x" * 81}, "invalid_name"),
    ({"world": "../secret"}, "unknown_scenario"),
    ({"world": []}, "unknown_scenario"),
    ({"seed": -1}, "invalid_seed"),
    ({"seed": True}, "invalid_seed"),
    ({"stations": 0}, "invalid_stations"),
    ({"stations": 99}, "invalid_stations"),
    ({"stations": 2.0}, "invalid_stations"),
    ({"worldScale": 0}, "invalid_world_scale"),
    ({"worldScale": "8"}, "invalid_world_scale"),
    ({"worldScale": float("nan")}, "invalid_world_scale"),
    ({"world": "planetary", "worldScale": 1}, "invalid_world_scale"),
    ({"ships": {"miner": 1}}, "invalid_ships"),
    ({"ships": {"miner": -1, "hauler": 2}}, "invalid_ships"),
    ({"ships": {"miner": 20, "hauler": 21}}, "invalid_ships"),
    ({"stock": {"metal": 1, "silicate": 1, "energy": float("inf")}}, "invalid_stock"),
    ({"stock": None}, "invalid_stock"),
    ({"settings": []}, "invalid_settings"),
    ({"settings": {"asteroids.number": 5}}, "invalid_settings"),
    ({"settings": {"asteroids.count": 0}}, "invalid_settings"),
    ({"slots": 11}, "invalid_slots"),
    ({"slots": 961}, "invalid_slots"),
    ({"worldScale": 1, "slots": 121}, "invalid_slots"),
])
def test_invalid_setups_change_nothing(lobby, changes, code):
    with pytest.raises(InvalidCommand) as error:
        lobby.command({"command": "start", "setup": {**default_setup().to_dict(), **changes}})
    assert error.value.code == code and lobby.session is None


@pytest.mark.parametrize("name", list_scenarios())
def test_the_largest_setup_starts(name):
    page = Lobby().page()
    world = next(w for w in page["worlds"] if w["defaults"]["world"] == name)
    n, scale = world["maxStations"], world["defaults"]["worldScale"]
    slots = int(2 * np.pi * world["ringRadius"] * scale / world["slotPitch"] + 1e-6)
    ships = {"miner": 0, "hauler": world["shipsPerStation"] * n}
    s = Session(read_setup({**world["defaults"], "stations": n, "ships": ships, "slots": slots}))
    for _ in range(20):
        s.advance()
    assert len(s.engine.ships) == ships["hauler"] and slots == {"base": 960, "planetary": 2160}[name]


def test_reference_orbits_of_the_client_are_current():
    """If this fails: python -m tests.generate_web_orbits"""
    saved, expected = json.loads(TARGET.read_text(encoding="utf-8")), cases()
    assert [c["scenario"] for c in saved] == [c["scenario"] for c in expected]
    for s, e in zip(saved, expected, strict=True):
        for a, b in zip(s["times"], e["times"], strict=True):
            assert np.allclose(a["pos"], b["pos"], atol=1e-6)


def test_the_worlds_of_the_client_tests_are_current():
    """If this fails: python -m tests.generate_web_orbits"""
    assert json.loads(WORLDS.read_text(encoding="utf-8")) == json.loads(json.dumps(worlds()))


def test_a_simulation_goes_on_from_its_file(lobby):
    with TestClient(create_app(lobby)) as c, c.websocket_connect("/ws") as ws:
        assert c.get("/session").status_code == c.get("/statistics").status_code == 400  # nothing is under way
        ws.send_json({"command": "start", "setup": default_setup("planetary", name="Far", seed=7).to_dict()})
        ws.send_json({"command": "speed", "value": 50})
        while receive(ws, "snapshot")["tick"] < 200:
            pass
        ws.send_json({"command": "pause", "value": True})
        answer = c.get("/session")
        saved = lobby.session.hello()
        assert answer.status_code == 200 and int(answer.headers["X-Tick"]) == lobby.session.engine.tick
        ws.send_json({"command": "exit"})
        receive(ws, "setup")
        assert c.post("/session", content=answer.content, headers={"Content-Type": "application/zip"}).status_code == 204
        assert receive(ws, "init")["setup"]["name"] == "Far"
        now = receive(ws, "snapshot")
        assert now["paused"] and now["speed"] == 50
        loaded = lobby.session.hello()
        assert [m for m in loaded if m["type"] != "init"] == [m for m in saved if m["type"] != "init"]
        assert loaded[0] == saved[0]


def test_the_ring_is_the_same_after_loading(session):
    s, _ = session
    loaded = read_session(write_session(s))
    assert loaded.ring() == s.ring() and any(x and x[2] >= 0 for x in loaded.ring()["slots"])
    assert loaded.report() == s.report() and loaded.advance() == []


def changed_file(data, **changes):
    """The file of a simulation with another header."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as old, zipfile.ZipFile(out, "w") as new:
        new.writestr("session.json", json.dumps({**json.loads(old.read("session.json")), **changes}))
        new.writestr("state", old.read("state"))
    return out.getvalue()


def test_files_that_are_not_simulations_change_nothing(lobby):
    lobby.command({"command": "start", "setup": default_setup().to_dict()})
    session, data = lobby.session, write_session(lobby.session)
    broken = [b"", b"{}", data[:-100], changed_file(data, kind="other"), changed_file(data, speed=3),
              changed_file(data, setup={}), changed_file(data, installed=5)]
    for code, files in {"invalid_session": broken, "other_version": [changed_file(data, version="0")]}.items():
        for bad in files:
            with pytest.raises(InvalidCommand) as error:
                lobby.load(bad)
            assert error.value.code == code and lobby.session is session
    assert lobby.load(changed_file(data))[0]["type"] == "init" and lobby.session is not session


def test_other_sites_cannot_load_a_simulation(lobby):
    lobby.command({"command": "start", "setup": default_setup().to_dict()})
    session = lobby.session
    with TestClient(create_app(lobby)) as c:
        answer = c.post("/session", content=write_session(session), headers={"Content-Type": "text/plain"})
        assert answer.status_code == 400 and answer.json()["code"] == "invalid_session" and lobby.session is session


def test_the_report_holds_all_that_is_measured(session):
    s, messages = session
    r = json.loads(json.dumps(s.report(), allow_nan=False))
    assert set(r["measures"]) == set(REPORTERS) and set(r["stations"]) == set(STATION_COLUMNS)
    assert {len(v) for v in r["measures"].values()} == {len(s.stats(0)["rows"])}
    events = [m["kind"] for m in messages if m["type"] == "event"]
    assert r["events"] == {k: events.count(k) for k in set(events)}
    assert sum(r["messages"].values()) == r["measures"]["messages"][-1] or s.engine.tick % 50
    assert all(p["value"] == p["initial"] for p in r["parameters"])


def test_the_report_names_what_the_simulation_measures():
    """If this fails, the new name is missing in web/src/i18n/en.ts."""
    text = (TARGET.parents[1] / "src" / "i18n" / "en.ts").read_text(encoding="utf-8")
    names = text[text.index("  measures: {"):text.index("  /** The kinds of events, in the plural. */")]
    assert [k for k in REPORTERS if k != "tick" and f" {k}: " not in names] == []

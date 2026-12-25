"""Regenerate web/test/orbits.json and web/test/worlds.json: python -m tests.generate_web_orbits"""

import json
from pathlib import Path

from hive_orbit.server.session import Session
from hive_orbit.server.setup import default_setup, describe_world
from hive_orbit.settings import list_scenarios

TARGET = Path(__file__).resolve().parent.parent / "web" / "test" / "orbits.json"
WORLDS = TARGET.with_name("worlds.json")  # what the setup page knows


def cases() -> list[dict]:
    out = []
    for name in list_scenarios():
        s = Session(default_setup(name))
        times = [{"t": t, "pos": s.engine.bodies.state(t)[0].tolist()} for t in (0.0, 0.5, 1234.25, 100_000.0)]
        out.append({"scenario": name, "bodies": s.init()["bodies"], "times": times})
    return out


def worlds() -> list[dict]:
    return [describe_world(name) for name in list_scenarios()]


if __name__ == "__main__":
    TARGET.write_text(json.dumps(cases()), encoding="utf-8")
    WORLDS.write_text(json.dumps(worlds()), encoding="utf-8")

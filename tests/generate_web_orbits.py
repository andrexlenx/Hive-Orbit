"""Regenerate web/test/orbits.json: python -m tests.generate_web_orbits"""

import json
from pathlib import Path

from hive_orbit.physics.scenario import list_scenarios
from hive_orbit.server.session import Session
from hive_orbit.server.setup import default_setup

TARGET = Path(__file__).resolve().parent.parent / "web" / "test" / "orbits.json"


def cases() -> list[dict]:
    out = []
    for name in list_scenarios():
        s = Session(default_setup(name))
        times = [{"t": t, "pos": s.engine.bodies.state(t)[0].tolist()} for t in (0.0, 0.5, 1234.25, 100_000.0)]
        out.append({"scenario": name, "bodies": s.init()["bodies"], "times": times})
    return out


if __name__ == "__main__":
    TARGET.write_text(json.dumps(cases()), encoding="utf-8")

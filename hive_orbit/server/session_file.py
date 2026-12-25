"""The file of a simulation under way: "Save simulation" makes one, "Load simulation" goes on from there.

It is a zip with two members: `session.json`, that anybody can read, and `state`, the simulation itself.
"""

from __future__ import annotations

import io
import json
import zipfile
from typing import Any

from hive_orbit.simulation.state import VERSION, load_state, save_state

from .session import SPEEDS, InvalidCommand, Session
from .setup import read_setup

HEADER, STATE = "session.json", "state"
KIND = "hive-orbit simulation"
MOST_BYTES = 1 << 30  # of the state: a zip can say little and hold much
LONGEST_HEADER = 1 << 24


def write_session(session: Session) -> bytes:
    header = {"kind": KIND, "version": VERSION, "tick": session.engine.tick, "speed": session.speed,
              "setup": session.setup.to_dict(), "installed": list(session.installed.items())}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(HEADER, json.dumps(header, indent=2, ensure_ascii=False))
        z.writestr(STATE, save_state(session.model))
    return out.getvalue()


def read_session(data: bytes) -> Session:
    """In pause, so that nothing moves before the person has seen it."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            header = json.loads(_member(z, HEADER, LONGEST_HEADER))
            if not isinstance(header, dict) or header.get("kind") != KIND:
                raise InvalidCommand("invalid_session")
            if header.get("version") != VERSION:
                raise InvalidCommand("other_version")
            setup, speed = read_setup(header["setup"]), header["speed"]
            installed = {int(ship): int(tick) for ship, tick in header["installed"]}
            model = load_state(_member(z, STATE, MOST_BYTES))
        session = Session(setup, model=model, installed=installed)
        session.paused, session.speed = True, SPEEDS[SPEEDS.index(speed)]
        session.hello()  # if something is missing, it is better to know before the other simulation is gone
    except InvalidCommand:
        raise
    except Exception as error:  # a damaged file can raise anything
        raise InvalidCommand("invalid_session") from error
    return session


def _member(z: zipfile.ZipFile, name: str, most: int) -> Any:
    if z.getinfo(name).file_size > most:
        raise InvalidCommand("invalid_session")
    return z.read(name)

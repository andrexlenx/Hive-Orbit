"""The files of scenarios/, one for each world."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .asteroids import Asteroids, Mining
from .behaviour import Behaviour
from .fields import Group, changed
from .ring import Ring
from .ships import Ships
from .stations import Stations

SCENARIO_DIR = Path(__file__).resolve().parents[2] / "scenarios"


@dataclass(frozen=True)
class Settings(Group):
    """Every parameter of a simulation. The first groups are the rules of the world, the last one
    is how the agents behave in it."""

    asteroids: Asteroids = Asteroids()
    mining: Mining = Mining()
    ships: Ships = Ships()
    ring: Ring = Ring()
    stations: Stations = Stations()
    behaviour: Behaviour = Behaviour()


def list_scenarios() -> list[str]:
    return sorted(p.stem for p in SCENARIO_DIR.glob("*.json"))


def read_scenario(id: str) -> dict[str, Any]:
    """The content of scenarios/<id>.json. Only listed ids are accepted."""
    if id not in list_scenarios():
        raise ValueError(f"unknown scenario: {id!r}")
    return json.loads((SCENARIO_DIR / f"{id}.json").read_text(encoding="utf-8"))


def load_settings(world: str, changes: Mapping[str, Any] | None = None) -> Settings:
    """The parameters of a world: the defaults, with what its file changes under "settings" and then `changes`."""
    return changed(Settings(), {**read_scenario(world).get("settings", {}), **(changes or {})})

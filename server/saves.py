"""The scenarios saved from the setup page, one JSON file each. They hold the initial parameters,
not a simulation under way."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

from .setup import InvalidSetup, Setup, read_setup

SAVE_DIR = Path(__file__).resolve().parent.parent / "saves"
log = logging.getLogger("uvicorn.error")


class Saves:
    def __init__(self, folder: Path = SAVE_DIR) -> None:
        self.folder = folder

    def all(self) -> dict[str, Setup]:
        """By id, which is the name of the file, in the order of the names that people see."""
        found = {}
        for path in self.folder.glob("*.json"):
            try:
                found[path.stem] = read_setup(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError) as error:
                log.warning("%s is not a scenario: %s", path, error)
        return dict(sorted(found.items(), key=lambda item: item[1].name.casefold()))

    def save(self, setup: Setup) -> str:
        """A scenario with the same name is replaced."""
        if not setup.name:
            raise InvalidSetup("invalid_name")
        same = [id for id, s in self.all().items() if s.name == setup.name]
        id = same[0] if same else self._new_id(setup.name)
        self.folder.mkdir(parents=True, exist_ok=True)
        self._path(id).write_text(json.dumps(setup.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return id

    def delete(self, id: Any) -> None:
        if not isinstance(id, str) or id not in self.all():  # so it cannot be a path to somewhere else
            raise InvalidSetup("unknown_scenario")
        self._path(id).unlink(missing_ok=True)

    def _path(self, id: str) -> Path:
        return self.folder / f"{id}.json"

    def _new_id(self, name: str) -> str:
        base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "scenario"
        id, n = base, 1
        while self._path(id).exists():
            n += 1
            id = f"{base}-{n}"
        return id

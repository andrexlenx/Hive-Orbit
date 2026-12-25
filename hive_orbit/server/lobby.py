"""The setup page and the simulation that starts from it: the browser shows one or the other."""

from __future__ import annotations

from typing import Any

from hive_orbit.settings import list_scenarios

from .saves import Saves
from .session import PROTOCOL_VERSION, InvalidCommand, Session
from .session_file import read_session
from .setup import InvalidSetup, Setup, default_setup, describe_world, read_setup


class Lobby:
    def __init__(self, setup: Setup | None = None, fault_rate: float = 0.0, saves: Saves | None = None) -> None:
        self.setup = setup or default_setup()  # what the page shows first
        self.fault_rate = fault_rate
        self.saves = saves or Saves()
        self.session: Session | None = None

    def hello(self) -> list[dict[str, Any]]:
        """What a client needs to draw the page from scratch."""
        return self.session.hello() if self.session else [self.page()]

    def page(self) -> dict[str, Any]:
        return {"type": "setup", "protocol": PROTOCOL_VERSION, "setup": self.setup.to_dict(),
                "worlds": [describe_world(world) for world in list_scenarios()], "saves": self._saves()}

    def advance(self) -> list[dict[str, Any]]:
        return self.session.advance() if self.session else []

    def command(self, d: Any) -> list[dict[str, Any]]:
        """Run a command from the browser and return the messages for all clients."""
        if not isinstance(d, dict):
            raise InvalidCommand("invalid_command")
        try:
            match d.get("command"):
                case "start":
                    setup = read_setup(d.get("setup"))
                    self.session = Session(setup, self.fault_rate)
                    self.setup = setup
                    return self.hello()
                case "save":
                    self.saves.save(read_setup(d.get("setup")))
                    return [{"type": "saves", "saves": self._saves()}]
                case "delete":
                    self.saves.delete(d.get("id"))
                    return [{"type": "saves", "saves": self._saves()}]
                case "exit":
                    self.session = None
                    return self.hello()
        except InvalidSetup as error:
            raise InvalidCommand(error.code) from error
        if self.session is None:
            raise InvalidCommand("invalid_command")
        return self.session.command(d)

    def load(self, data: bytes) -> list[dict[str, Any]]:
        """Go on with the simulation of a file, instead of what is there now."""
        self.session = read_session(data)
        self.setup = self.session.setup
        return self.hello()

    def _saves(self) -> list[dict[str, Any]]:
        return [{"id": id, "setup": setup.to_dict()} for id, setup in self.saves.all().items()]

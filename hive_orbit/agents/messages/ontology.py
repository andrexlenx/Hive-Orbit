"""The `hive-orbit` ontology: what a message can be about.

A content travels as plain JSON, with a key that says what it is: "action", "predicate" or
"concept". Whoever receives it turns it back into one of these classes with `decode`, which
refuses everything else.
"""

from __future__ import annotations

from dataclasses import dataclass, fields
from enum import StrEnum
from math import isfinite
from typing import Any, ClassVar


class InvalidContent(ValueError):
    pass


class Reason(StrEnum):
    NO_HOLD = "no-hold"
    LOW_ENERGY = "low-energy"
    NO_ROUTE = "no-route"
    NOT_WORTH_IT = "not-worth-it"
    BUSY = "busy"
    GONE = "gone"
    LATE = "late"
    OUTBID = "outbid"
    TAKEN = "taken"
    NOT_UNDERSTOOD = "not-understood"


@dataclass(frozen=True)
class Content:
    KIND: ClassVar[str] = "concept"
    NAME: ClassVar[str] = ""

    def encode(self) -> dict[str, Any]:
        out: dict[str, Any] = {self.KIND: self.NAME}
        for f in fields(self):
            value = getattr(self, f.name)
            if isinstance(value, tuple):
                value = [v.encode() if isinstance(v, Content) else v for v in value]
            out[f.name] = value.encode() if isinstance(value, Content) else value
        return out


@dataclass(frozen=True)
class Cargo(Content):
    NAME: ClassVar[str] = "cargo"
    metal: float
    silicate: float

    @property
    def amount(self) -> float:
        return self.metal + self.silicate


@dataclass(frozen=True)
class Site(Content):
    """What a miner knows of the deposit where it digs."""

    NAME: ClassVar[str] = "site"
    asteroid: str
    grade: float
    remaining: float  # share of the deposit
    waiting: float  # cargo that waits for a hauler
    tick: int


@dataclass(frozen=True)
class Mark(Content):
    """A hauler was waiting at this asteroid: better to look elsewhere."""

    NAME: ClassVar[str] = "mark"
    asteroid: str
    tick: int


@dataclass(frozen=True)
class Found(Content):
    """A station pays for a founder, which goes to open another one."""

    KIND: ClassVar[str] = "action"
    NAME: ClassVar[str] = "found"
    station: str  # who pays
    place: str  # name of the new one


@dataclass(frozen=True)
class Need(Content):
    """Of the materials at a station, from 0, the warehouse is full, to 1, it is empty."""

    KIND: ClassVar[str] = "predicate"
    NAME: ClassVar[str] = "need"
    station: str
    metal: float
    silicate: float
    queue: int  # ships that wait for a terminal
    terminals: int
    tick: int


@dataclass(frozen=True)
class SiteReport(Content):
    KIND: ClassVar[str] = "predicate"
    NAME: ClassVar[str] = "site-report"
    sites: tuple[Site, ...]
    marks: tuple[Mark, ...]


@dataclass(frozen=True)
class PickUp(Content):
    KIND: ClassVar[str] = "action"
    NAME: ClassVar[str] = "pick-up"
    asteroid: str
    cargo: Cargo
    rate: float  # cargo dug per tick
    energy: float  # that the miner would like to receive


@dataclass(frozen=True)
class Rescue(Content):
    KIND: ClassVar[str] = "action"
    NAME: ClassVar[str] = "rescue"
    ship: str
    position: tuple[float, float]
    velocity: tuple[float, float]
    cargo: Cargo
    energy: float  # left in the battery


@dataclass(frozen=True)
class Dock(Content):
    KIND: ClassVar[str] = "action"
    NAME: ClassVar[str] = "dock"
    station: str
    cargo: Cargo
    energy: float


@dataclass(frozen=True)
class Terminal(Content):
    """The answer to `Dock`: where to go."""

    NAME: ClassVar[str] = "terminal"
    number: int


@dataclass(frozen=True)
class FillArc(Content):
    """Put a collector in one of some slots of the Dyson ring, one beside the other."""

    KIND: ClassVar[str] = "action"
    NAME: ClassVar[str] = "fill-arc"
    station: str
    first: int  # slot
    slots: int  # how many
    built: int  # collectors that this station has built so far

    def covers(self, ring: int) -> list[int]:
        """The slots, in a ring of that many."""
        return [(self.first + k) % ring for k in range(self.slots)]


@dataclass(frozen=True)
class Offer(Content):
    """What a hauler promises, or what it has done."""

    NAME: ClassVar[str] = "offer"
    arrival: int  # tick
    cargo: float  # that it takes or, if negative, that it hands over
    energy: float  # that it gives


@dataclass(frozen=True)
class Because(Content):
    NAME: ClassVar[str] = "reason"
    code: Reason


CONTENTS = {(c.KIND, c.NAME): c for c in (
    Cargo, Site, Mark, Found, Need, SiteReport, PickUp, Rescue, Dock, Terminal, FillArc, Offer, Because)}


def decode(d: Any) -> Content:
    """The content of a message. Raises InvalidContent if it is not in the ontology."""
    if not isinstance(d, dict):
        raise InvalidContent(f"not an object: {d!r}")
    for kind in ("action", "predicate", "concept"):
        cls = CONTENTS.get((kind, d[kind])) if isinstance(d.get(kind), str) else None
        if cls is not None:
            values = {k: v for k, v in d.items() if k != kind}
            if values.keys() != {f.name for f in fields(cls)}:
                raise InvalidContent(f"wrong fields for {cls.NAME}: {sorted(values)}")
            return cls(**{f.name: _value(str(f.type), values[f.name]) for f in fields(cls)})
    raise InvalidContent(f"unknown content: {d!r}")


def _value(kind: str, v: Any) -> Any:
    number = isinstance(v, (int, float)) and not isinstance(v, bool) and isfinite(v)  # numpy floats too
    match kind:
        case "float" if number:
            return float(v)
        case "int" if type(v) is int:
            return v
        case "str" if isinstance(v, str):
            return v
        case "Reason" if v in list(Reason):
            return Reason(v)
        case "Cargo" if isinstance(cargo := decode(v), Cargo):
            return cargo
        case "tuple[float, float]" if isinstance(v, (list, tuple)) and len(v) == 2:
            return tuple(_value("float", x) for x in v)
        case "tuple[Site, ...]" if isinstance(v, (list, tuple)):
            sites = tuple(decode(x) for x in v)
            if all(isinstance(x, Site) for x in sites):
                return sites
        case "tuple[Mark, ...]" if isinstance(v, (list, tuple)):
            marks = tuple(decode(x) for x in v)
            if all(isinstance(x, Mark) for x in marks):
                return marks
    raise InvalidContent(f"not a {kind}: {v!r}")

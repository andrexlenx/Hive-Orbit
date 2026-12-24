"""How a parameter is declared: once, with its default and the values that it can take.

    dig_rate: float = number(0.01, 0.0001, 1, "cargo/tick")

Parameters are kept in groups, frozen dataclasses that can hold other groups, and each one is
known by its path, such as "mining.dig_rate". Changes come from files, from the command line and
from the browser as a dictionary {path: value}, and nothing gets in without a check.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import Field, field, fields, replace
from math import isfinite
from typing import Any


class InvalidSetting(ValueError):
    pass


class Group:
    """Base of the groups. `group["miner"]` is the same as `group.miner`."""

    def __getitem__(self, name: str) -> Any:
        return getattr(self, name)


# --- declaration ---------------------------------------------------------------------------------


def number(default: float, low: float, high: float, unit: str = "") -> Any:
    """Between two limits, both included. If the default is an int, only whole numbers are valid."""
    return field(default=default, metadata={"kind": "number", "min": low, "max": high, "unit": unit})


def numbers(default: tuple[float, ...], low: float, high: float, unit: str = "") -> Any:
    """As many as in the default, each one between the limits."""
    return field(default=default, metadata={"kind": "numbers", "min": low, "max": high, "unit": unit})


def switch(default: bool) -> Any:
    return field(default=default, metadata={"kind": "switch"})


# --- use -----------------------------------------------------------------------------------------


def leaves(group: Group, prefix: str = "") -> Iterator[tuple[str, Field, Any]]:
    """Path, declaration and value of every parameter."""
    for f in fields(group):
        value = getattr(group, f.name)
        if isinstance(value, Group):
            yield from leaves(value, f"{prefix}{f.name}.")
        else:
            yield prefix + f.name, f, value


def changed[G: Group](group: G, changes: Mapping[str, Any]) -> G:
    """A copy with other values, by path. Raises InvalidSetting if one of them is not valid."""
    known = {path: f for path, f, _ in leaves(group)}
    for path in changes:
        if path not in known:
            raise InvalidSetting(f"unknown parameter: {path}")
    return _changed(group, {path: _checked(path, known[path], value) for path, value in changes.items()})


def differences(group: Group, base: Group) -> dict[str, Any]:
    """What has to change in `base` to get `group`."""
    return {path: value for (path, _, value), (_, _, old) in zip(leaves(group), leaves(base), strict=True)
            if value != old}


def describe(group: Group) -> list[dict[str, Any]]:
    """What a form needs to know of each parameter: path, value, kind and, for numbers, limits and unit."""
    return [{"path": path, "value": value, "whole": _whole(f), **f.metadata} if "min" in f.metadata
            else {"path": path, "value": value, **f.metadata} for path, f, value in leaves(group)]


def ordered(group: Group, low: str, high: str) -> None:
    """For `__post_init__`: the first parameter cannot be larger than the second."""
    if group[low] > group[high]:
        raise InvalidSetting(f"{low} is larger than {high}: {group[low]} and {group[high]}")


def _changed[G: Group](group: G, changes: dict[str, Any]) -> G:
    here: dict[str, Any] = {}
    inside: dict[str, dict[str, Any]] = {}
    for path, value in changes.items():
        name, _, rest = path.partition(".")
        if rest:
            inside.setdefault(name, {})[rest] = value
        else:
            here[name] = value
    return replace(group, **here, **{name: _changed(group[name], c) for name, c in inside.items()})


def _whole(f: Field) -> bool:
    return all(type(x) is int for x in (f.default if isinstance(f.default, tuple) else (f.default,)))


def _checked(path: str, f: Field, value: Any) -> Any:
    limits = f.metadata

    def valid(x: Any) -> bool:
        kind = type(x) is int or type(x) is float and not _whole(f)  # a bool is not a number
        return kind and isfinite(x) and limits["min"] <= x <= limits["max"]

    match limits["kind"]:
        case "number" if valid(value):
            return type(f.default)(value)
        case "numbers" if isinstance(value, (list, tuple)) and len(value) == len(f.default) and all(map(valid, value)):
            return tuple(type(f.default[0])(x) for x in value)
        case "switch" if type(value) is bool:
            return value
    raise InvalidSetting(f"invalid value for {path}: {value!r}")

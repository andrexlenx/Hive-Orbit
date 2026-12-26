"""A whole simulation as bytes, at any tick, and back: it goes on as if it had never stopped.

The bytes are a pickle, and an ordinary pickle can run any code when it is read. These may come
from somebody else, so `load_state` only accepts the classes that a simulation is made of. Code is
never in the bytes: functions and methods are there by name.
"""

from __future__ import annotations

import io
import pickle
from types import MethodType
from typing import Any

import mesa
from mesa.time import EventGenerator

from .metrics import REPORTERS
from .model import HiveOrbit

# To be increased when a class of the simulation gets, loses or renames an attribute: what was
# saved before cannot go on. tests/test_state.py finds out when this is needed.
STATE_VERSION = 2
VERSION = f"{STATE_VERSION}, mesa {mesa.__version__}"  # Mesa's own objects are in the state too

PACKAGES = ("hive_orbit.agents.", "hive_orbit.physics.", "hive_orbit.settings.", "hive_orbit.simulation.")
OTHERS = {
    ("builtins", "list"), ("builtins", "set"), ("collections", "Counter"), ("collections", "defaultdict"), ("random", "Random"),
    ("mesa.agentset", "_HardKeyAgentSet"), ("mesa.datacollection", "DataCollector"),
    ("mesa.experimental.data_collection.dataset", "DataRegistry"),
    ("mesa.experimental.scenarios.scenario", "Scenario"),
    *(("mesa.time.events", name) for name in ("Event", "EventGenerator", "EventList", "Priority", "Schedule")),
    ("numpy", "dtype"), ("numpy", "ndarray"), ("numpy._core.multiarray", "_reconstruct"),
    ("numpy._core.multiarray", "scalar"), ("numpy._core.numeric", "_frombuffer"),
    ("numpy.random._pickle", "__generator_ctor"), ("numpy.random._pickle", "__bit_generator_ctor"),
    ("numpy.random._pcg64", "PCG64"), ("numpy.random.bit_generator", "SeedSequence"),
    ("numpy.random.bit_generator", "__pyx_unpickle_SeedSequence"),
}
# The methods that Mesa, or the network, keeps in order to call them later
METHODS = {(cls, name): getattr(cls, name) for cls, names in {
    HiveOrbit: ("step", "_wrapped_step", "_do_step", "_position"), EventGenerator: ("_execute_and_reschedule",),
}.items() for name in names}


class InvalidState(ValueError):
    pass


class _Pickler(pickle.Pickler):
    def persistent_id(self, obj: Any) -> tuple[Any, ...] | None:
        if isinstance(obj, MethodType) and (type(obj.__self__), obj.__name__) in METHODS:
            return "method", obj.__self__, obj.__name__
        name = _REPORTER_NAMES.get(id(obj))
        return name and ("reporter", name)


_REPORTER_NAMES = {id(reporter): name for name, reporter in REPORTERS.items()}


class _Unpickler(pickle.Unpickler):
    def persistent_load(self, pid: Any) -> Any:
        match pid:
            case "method", owner, str(name) if (type(owner), name) in METHODS:
                return MethodType(METHODS[type(owner), name], owner)
            case "reporter", str(name) if name in REPORTERS:
                return REPORTERS[name]
        raise InvalidState(f"unknown reference: {pid!r}")

    def find_class(self, module: str, name: str) -> Any:
        if (module, name) in OTHERS:
            return super().find_class(module, name)
        if f"{module}.".startswith(PACKAGES):
            found = super().find_class(module, name)
            if isinstance(found, type) and found.__module__ == module:
                return found
        raise InvalidState(f"not part of a simulation: {module}.{name}")


def save_state(model: HiveOrbit) -> bytes:
    """Between two ticks."""
    out = io.BytesIO()
    _Pickler(out, protocol=5).dump(model)
    return out.getvalue()


def load_state(data: bytes) -> HiveOrbit:
    """Raises InvalidState if the bytes are not a simulation."""
    try:
        model = _Unpickler(io.BytesIO(data)).load()
    except InvalidState:
        raise
    except Exception as error:  # damaged bytes can raise anything
        raise InvalidState(str(error)) from error
    if not isinstance(model, HiveOrbit):
        raise InvalidState("not a simulation")
    return model

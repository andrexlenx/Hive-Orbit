import hashlib
import io
import json
import pickle
import pkgutil
from dataclasses import fields, is_dataclass
from importlib import import_module

import pytest

import hive_orbit
from hive_orbit.settings import load_settings
from hive_orbit.simulation import HiveOrbit
from hive_orbit.simulation import state as states
from hive_orbit.simulation.state import PACKAGES, STATE_VERSION, InvalidState, load_state, save_state

from .trace_engine import follow

# The version of the state, and what it is made of. If the test below fails, increase STATE_VERSION in
# hive_orbit/simulation/state.py, so that older files are refused, and write here what the test says.
SHAPE = (1, "b5ff23abaafdc4b8")


def busy(name: str, ticks: int) -> HiveOrbit:
    """Two rich stations, one of which founds a third, and some faults."""
    settings = load_settings(name, {"ships.fault_rate": 0.001})
    model = HiveOrbit(name, settings=settings, stations=2, stock={"metal": 60.0, "silicate": 120.0, "energy": 400.0})
    next(iter(model.stations.values())).production.goal = "founder"
    for _ in range(ticks):
        model.step()
    return model


@pytest.mark.parametrize(("name", "ticks"), [("base", 0), ("base", 1130), ("planetary", 700)])
def test_a_simulation_goes_on_as_if_it_had_never_stopped(name, ticks):
    model = busy(name, ticks)
    saved = save_state(model)
    loaded = load_state(saved)
    assert save_state(model) == saved, "saving has changed something"
    there, here = follow(loaded, 600), follow(model, 600)
    assert there.hash.hexdigest() == here.hash.hexdigest() and here.kinds
    assert loaded.metrics.model_vars == model.metrics.model_vars and loaded.metrics.tables == model.metrics.tables
    assert loaded.happened == model.happened and loaded.news == model.news


class Bomb:
    def __init__(self, function, *args):
        self.call = function, args

    def __reduce__(self):
        return self.call


@pytest.mark.parametrize("content", [
    Bomb(print, "run"), Bomb(eval, "1"), Bomb(getattr, HiveOrbit, "step"), load_settings, pkgutil.iter_modules, {"a": 1},
], ids=str)
def test_only_simulations_are_read(content, capsys):
    with pytest.raises(InvalidState):
        load_state(pickle.dumps(content))
    assert capsys.readouterr().out == ""


def test_damaged_bytes_are_refused():
    data = save_state(HiveOrbit())
    for bad in (b"", b"nothing", data[: len(data) // 2]):
        with pytest.raises(InvalidState):
            load_state(bad)


def test_methods_are_only_the_known_ones():
    class Sly(pickle.Pickler):
        def persistent_id(self, obj):
            return ("method", model, "__reduce_ex__") if obj is here else states._Pickler.persistent_id(self, obj)

    model, out, here = HiveOrbit(), io.BytesIO(), object()
    Sly(out, 5).dump(here)
    with pytest.raises(InvalidState, match="unknown reference"):
        load_state(out.getvalue())


def shape() -> str:
    """A fingerprint of the attributes of all the classes that can be in a state."""
    found: dict[str, set[str]] = {}
    for module in pkgutil.walk_packages(hive_orbit.__path__, "hive_orbit."):
        if module.name.startswith(PACKAGES) and not module.name.endswith("__main__"):
            for cls in vars(import_module(module.name)).values():
                if isinstance(cls, type) and cls.__module__ == module.name and is_dataclass(cls):
                    found[f"{module.name}.{cls.__name__}"] = {f.name for f in fields(cls)}

    class Look(states._Pickler):
        def persistent_id(self, obj):
            cls = type(obj)
            if cls.__module__.startswith(PACKAGES) and hasattr(obj, "__dict__"):
                found.setdefault(f"{cls.__module__}.{cls.__name__}", set()).update(vars(obj))
            return super().persistent_id(obj)

    for hull in ("collector", "founder"):  # nobody has one at the start
        model = HiveOrbit()
        station, = model.stations.values()
        model.engine.go_to(0, int(model.environment.asteroids[0]), 0.4)
        ship = model.engine.build(station.body, hull)
        model.environment.founders[station.body] = ship  # where a founder would go
        model.add_ship(ship)
        Look(io.BytesIO(), 5).dump(model)
    return hashlib.sha256(json.dumps({k: sorted(v) for k, v in sorted(found.items())}).encode()).hexdigest()[:16]


def test_the_version_follows_what_the_state_is_made_of():
    assert SHAPE == (STATE_VERSION, shape())

"""Experiments without the map, one process for each seed.

python -m hive_orbit.simulation [--scenario base] [--seeds 1-6] [--ticks 10000] [--stations 1] [--set transport=false] [--csv out.csv]

`--set` changes one of the rules in settings/rules.py and can be repeated. The CSV holds the metrics
of every simulation, one row every 50 ticks.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from typing import Any

import pandas as pd

from hive_orbit.physics.scenario import list_scenarios
from hive_orbit.settings.rules import load_rules

from .model import HiveOrbit

SUMMARY = ["delivered", "collectors", "harvested", "energy", "stations", "miners", "haulers", "served", "stranded", "rescued", "lost"]


def simulate(seed: int, scenario: str, ticks: int, changes: dict[str, Any], stations: int = 1) -> pd.DataFrame:
    model = HiveOrbit(scenario, seed, rules=load_rules(scenario, **changes), stations=stations)
    for _ in range(ticks):
        model.step()
    metrics = model.metrics.get_model_vars_dataframe()
    metrics.insert(0, "seed", seed)
    return metrics


def seeds(text: str) -> list[int]:
    """"3" or "1-6"."""
    first, _, last = text.partition("-")
    return list(range(int(first), int(last or first) + 1))


def change(text: str) -> tuple[str, Any]:
    name, _, value = text.partition("=")
    return name, json.loads(value)


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m hive_orbit.simulation", description="Experiments without the map.")
    p.add_argument("--scenario", choices=list_scenarios(), default="base")
    p.add_argument("--seeds", type=seeds, default=seeds("1-6"), help="one, or a range such as 1-6")
    p.add_argument("--ticks", type=int, default=10_000)
    p.add_argument("--stations", type=int, default=1, help="how many MegaStations")
    p.add_argument("--set", type=change, action="append", default=[], metavar="RULE=VALUE", dest="changes",
                   help="change a rule: the value is in JSON, as in transport=false")
    p.add_argument("--csv", help="file for the metrics of all the simulations")
    a = p.parse_args()

    run = partial(simulate, scenario=a.scenario, ticks=a.ticks, changes=dict(a.changes), stations=a.stations)
    with ProcessPoolExecutor() as pool:
        results = list(pool.map(run, a.seeds))
    last = pd.DataFrame([r.iloc[-1] for r in results]).set_index("seed")[SUMMARY]
    last.index = last.index.astype(int)
    last.loc["mean"] = last.mean()
    print(last.round(1).to_string())
    if a.csv:
        pd.concat(results).to_csv(a.csv, index=False)


if __name__ == "__main__":
    main()

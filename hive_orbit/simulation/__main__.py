"""Experiments without the map, one process for each seed.

python -m hive_orbit.simulation [--scenario base] [--seeds 1-6] [--ticks 10000] [--stations 1]
    [--set asteroids.count=200] [--stock energy=300] [--csv out.csv]
python -m hive_orbit.simulation --list

`--set` changes a parameter, `--stock` what each station owns at the start. Both can be repeated. `--list`
shows all the parameters. The CSV holds the metrics of every simulation, one row every 50 ticks.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from typing import Any

import pandas as pd

from hive_orbit.settings import InvalidSetting, Settings, describe, list_scenarios, load_settings, read_scenario

from .model import HiveOrbit

STOCK = ("metal", "silicate", "energy")
SUMMARY = ["delivered", "collectors", "harvested", "energy", "stations", "upgrades", "miners", "haulers", "served", "stranded", "rescued", "lost"]


def simulate(
    seed: int, scenario: str, ticks: int, settings: Settings, stock: dict[str, float], stations: int = 1
) -> pd.DataFrame:
    model = HiveOrbit(scenario, seed, settings=settings, stations=stations, stock=stock)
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
    path, _, value = text.partition("=")
    return path, json.loads(value)


def amount(text: str) -> tuple[str, float]:
    kind, _, value = text.partition("=")
    if kind not in STOCK or not 0 <= float(value) < float("inf"):
        raise ValueError(text)
    return kind, float(value)


def show(settings: Settings) -> None:
    """Each parameter with its value and its limits."""
    for p in describe(settings):
        limits = f"from {p['min']:g} to {p['max']:g} {p['unit']}" if "min" in p else "true or false"
        print(f"{p['path']:45} {json.dumps(p['value']):28} {limits.strip()}")


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m hive_orbit.simulation", description="Experiments without the map.")
    p.add_argument("--scenario", choices=list_scenarios(), default="base")
    p.add_argument("--seeds", type=seeds, default=seeds("1-6"), help="one, or a range such as 1-6")
    p.add_argument("--ticks", type=int, default=10_000)
    p.add_argument("--stations", type=int, default=1, help="how many MegaStations")
    p.add_argument("--set", type=change, action="append", default=[], metavar="PATH=VALUE", dest="changes",
                   help="change a parameter: the value is in JSON, as in stations.founding=false")
    p.add_argument("--stock", type=amount, action="append", default=[], metavar="KIND=AMOUNT",
                   help="metal, silicate or energy that each station has at the start, or all of them with stations.shared_stock=true")
    p.add_argument("--list", action="store_true", help="show the parameters, and do nothing else")
    p.add_argument("--csv", help="file for the metrics of all the simulations")
    a = p.parse_args()

    try:
        settings = load_settings(a.scenario, dict(a.changes))
    except InvalidSetting as error:
        p.error(str(error))
    if a.list:
        show(settings)
        return
    stock = {**read_scenario(a.scenario)["stock"], **dict(a.stock)}
    run = partial(simulate, scenario=a.scenario, ticks=a.ticks, settings=settings, stock=stock, stations=a.stations)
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

"""Usage: python -m hive_orbit.server [--scenario base] [--seed 1] [--world-scale 8] [--stations 1] [--fault-rate 0] [--port 8000]

The simulation starts from the setup page in the browser: the options change what it shows first.
"""

import argparse

import uvicorn

from hive_orbit.physics.scenario import list_scenarios

from .app import create_app
from .lobby import Lobby
from .setup import InvalidSetup, default_setup, read_setup

p = argparse.ArgumentParser(prog="python -m hive_orbit.server")
p.add_argument("--scenario", choices=list_scenarios(), default="base")
p.add_argument("--seed", type=int)
p.add_argument("--world-scale", type=float, help="how much larger the world is than ships and stations")
p.add_argument("--stations", type=int, help="how many MegaStations")
p.add_argument("--fault-rate", type=float, default=0.0,
               help="chance per tick that the battery of a ship on a trip leaks: 0.0003 gives a few derelicts")
p.add_argument("--port", type=int, default=8000)
a = p.parse_args()

try:
    setup = default_setup(a.scenario, seed=a.seed, world_scale=a.world_scale, stations=a.stations)
    lobby = Lobby(read_setup(setup.to_dict()), a.fault_rate)
except InvalidSetup as error:
    p.error(f"the scenario does not allow this value: {error}")
print(f"Open http://localhost:{a.port} in the browser")
app = create_app(lobby)
uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning")

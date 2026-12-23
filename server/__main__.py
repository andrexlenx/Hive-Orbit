"""Usage: python -m server [--scenario base] [--seed 1] [--world-scale 8] [--fault-rate 0] [--port 8000]"""

import argparse

import uvicorn

from physics.scenario import list_scenarios

from .app import create_app
from .session import Session

p = argparse.ArgumentParser(prog="python -m server")
p.add_argument("--scenario", choices=list_scenarios(), default="base")
p.add_argument("--seed", type=int, default=1)
p.add_argument("--world-scale", type=float, help="how much larger the world is than ships and stations")
p.add_argument("--fault-rate", type=float, default=0.0,
               help="chance per tick that the battery of a ship on a trip leaks: 0.0003 gives a few derelicts")
p.add_argument("--port", type=int, default=8000)
a = p.parse_args()

print(f"Open http://localhost:{a.port} in the browser")
app = create_app(Session(a.scenario, a.seed, a.world_scale, a.fault_rate))
uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning")

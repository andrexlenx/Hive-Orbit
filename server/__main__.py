"""Avvio: python -m server [--scenario base] [--seed 1] [--porta 8000]"""

import argparse

import uvicorn

from fisica.scenario import elenco_scenari

from .app import crea_app
from .sessione import Sessione

p = argparse.ArgumentParser(prog="python -m server")
p.add_argument("--scenario", choices=elenco_scenari(), default="base")
p.add_argument("--seed", type=int, default=1)
p.add_argument("--porta", type=int, default=8000)
a = p.parse_args()

print(f"Apri http://localhost:{a.porta} nel browser")
uvicorn.run(crea_app(Sessione(a.scenario, a.seed)), host="127.0.0.1", port=a.porta, log_level="warning")

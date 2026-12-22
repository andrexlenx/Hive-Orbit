"""Rebuilds every drawing in web/src/art."""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
VARIANTS = [
    "--seed 13 --length 2.3 --thickness 0.7 --waist 0 --palette stony --out AsteroidStony.svg",
    "--seed 8 --length 1.15 --thickness 0.95 --waist 0 --palette carbon --out AsteroidCarbon.svg",
    "--seed 21 --length 1.9 --thickness 0.8 --waist 0.24 --palette metallic --out AsteroidMetallic.svg",
]


def run(command):
    subprocess.run([sys.executable, *command], check=True)


LAST = HERE / "make_outlines.py"          # it reads the drawings
commands = [[p] for p in sorted(HERE.glob("make_*.py")) if p not in (Path(__file__).resolve(), LAST)]
commands += [[HERE / "make_asteroid.py", *v.split()] for v in VARIANTS]
with ThreadPoolExecutor(4) as pool:
    list(pool.map(run, commands))
run([LAST])

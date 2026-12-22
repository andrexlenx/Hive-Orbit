# Hive-Orbit

Project for the teaching "Artifical And Swarm Intelligence"

Multi-agent simulation in space: autonomous ships mine asteroids and build a Dyson swarm, with no central coordinator.

So far there are orbits, gravity, ship guidance and the map in the browser. A placeholder pilot (`server/demo.py`) sends the ships back and forth between the station and the asteroids. Docking and the real agents come in the next steps.

## Getting started

You need Python 3.12 or later and Node 22.18 or later.

```sh
python -m venv .venv
source .venv/bin/activate        # on Windows: .venv\Scripts\activate
pip install -e ".[server,dev]"
npm --prefix web ci
npm --prefix web run build
python -m server
```

Then open http://localhost:8000. Use `--scenario planetary` to start with planets and moons.

To work on the interface, keep `python -m server` running and start `npm --prefix web run dev`.

## Structure

| Folder | Contents |
| --- | --- |
| `physics/` | the engine: celestial bodies, orbits, gravity, ships, guidance. Depends only on numpy |
| `scenarios/` | the worlds, in JSON |
| `server/` | FastAPI and WebSocket |
| `web/` | map in PixiJS, panels in React |
| `web/src/i18n/` | texts of the interface |
| `web/src/art/` | drawings of ships, stations and celestial bodies, in SVG |
| `art/` | scripts that make the drawings, and [how to animate them](art/README.md) |
| `tests/` | tests of the engine, the server and the drawings |

## Proportions

Lengths are in units of 1,000 Orbit ship units: a Hauler is 1.22 long and the MegaStation about 5.5.

`world_scale` in a scenario enlarges everything except ships and stations: bodies, orbits, boundary and Dyson ring. With the default of 8, Earth has a radius of 32. Periods stay the same: masses, thrust and communication radius are scaled to match, so travel times and energy budgets do not change.

To try other values, use the "World scale" menu in the browser or `python -m server --world-scale 16`.

## Sending a ship somewhere

```python
trip = engine.estimate_trip(ship, target, pace=0.4)  # plans without leaving
trip.duration, trip.energy
engine.go_to(ship, target, pace=0.4)                 # leaves
```

- `target` is the index of an asteroid or a station. The ship stops beside it and then moves with it.
- `pace` is the share of the thrust to use, from 0 to 1. Slower trips cost less energy.
- The path goes around stars, planets, moons and asteroids, wherever they will be during the trip. Both calls return `None` when no route exists at that moment, for example because another asteroid covers the target.
- Ships do not avoid each other yet.

## Adding a planet or a moon

Add an entry to `bodies` in the scenario file, with sizes at world scale 1:

```json
{
  "name": "Moon", "kind": "moon", "radius": 1.1, "mu": 0.0001,
  "parent": "Earth",
  "orbit": { "a": 14, "e": 0.03, "omega": 0, "m0": 2.0 }
}
```

- `mu` is the mass multiplied by G. A body with `mu` above 0 attracts ships.
- `orbit` is relative to `parent`: semi-major axis, eccentricity, angle of the periapsis, starting position. Angles are in radians; `"direction": -1` gives a clockwise orbit.

Bodies follow analytic orbits and do not disturb each other. Ships feel the gravity of all of them.

## Adding a language

The server sends codes, never sentences: every text lives in `web/src/i18n/`. Copy `en.ts` to a new file, translate it, and add it to `locales` in `index.ts`. TypeScript reports missing keys, and the language menu appears once there are two languages.

## Tests

```sh
pytest
npm --prefix web test
```

After changing a scenario or the orbits, regenerate the reference used by the client tests with `python -m tests.generate_web_orbits`.

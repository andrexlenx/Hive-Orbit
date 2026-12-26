# The software

How the simulator is made, module by module, and how to change it. What the agents decide and what their messages mean is in [The swarm](swarm.md): here you only find where that code is.

- [Overview](#overview)
- [Architecture](#architecture)
- [One tick](#one-tick)
- [Parameters and scenarios](#parameters-and-scenarios)
- [Physics engine](#physics-engine)
- [Agents and simulation](#agents-and-simulation)
- [Server](#server)
- [Web interface](#web-interface)
- [Files and formats](#files-and-formats)
- [Running it](#running-it)
- [Tests and checks](#tests-and-checks)
- [Extending the system](#extending-the-system)
- [Known limits](#known-limits)

## Overview

Hive-Orbit has two halves: a simulator in Python, which computes everything, and an interface in the browser, which shows it and gives commands. The simulator works in discrete time, and its unit of time is the **tick**. With the same seed, parameters and machine, a simulation always gives the same result.

| Layer | Technology | Use |
| --- | --- | --- |
| Computation | Python 3.12 or later, NumPy, Numba | Physics engine; Numba compiles the heaviest loops |
| Agents | Mesa 3.5 | Model, activation of the agents, collection of the metrics |
| Server | FastAPI, Uvicorn | WebSocket for the simulation, HTTP for the files |
| Interface | TypeScript, React 19, PixiJS 8, Vite | Pages and panels in React, map in PixiJS |
| Tests | pytest, `node --test` | Simulator, drawings and logic of the interface |

The folders of the repository are listed in the [main README](../README.md#structure).

## Architecture

The whole state of the simulation is in the Python process. The browser decides nothing, and can be closed and opened again at any moment.

```mermaid
flowchart TD
    subgraph web["web: interface in the browser"]
        direction TB
        pages["<b>Pages</b><br/>React"]
        map["<b>Map</b><br/>PixiJS"]
        sound["<b>Sound</b><br/>Web Audio"]
    end
    server["<b>server</b><br/>setup page, commands,<br/>state for the browsers"]
    simulation["<b>simulation</b><br/>the Mesa model, which<br/>joins all the rest"]
    agents["<b>agents</b><br/>who decides,<br/>and the messages"]
    physics["<b>physics</b><br/>orbits, routes,<br/>docking, contacts"]
    settings["<b>settings</b><br/>parameters, worlds"]
    web <-->|"WebSocket: commands, state<br/>HTTP: files"| server
    server --> simulation
    simulation --> agents
    simulation --> physics
    agents --> physics
    agents --> settings
    physics --> settings
```

A package only uses those below it, including the ones that are not next to it. Four rules follow:

- **`settings` depends on nothing.** Each parameter is declared only once, with its limits.
- **`physics` does not know the agents.** It receives requests, carries them out or refuses them, and returns events. It depends only on `settings`, NumPy and Numba.
- **`agents` reaches the model without importing it.** Each agent receives the model when it is created. Its imports from `simulation` are only for type checking.
- **The server sends codes, never sentences.** All the texts are in the interface, in `web/src/i18n/`, so a new language does not touch the simulator.

## One tick

Time only advances in `HiveOrbit.step()`, in `simulation/model.py`. The server calls it at regular intervals, the experiments call it in a loop.

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Session
    participant M as HiveOrbit
    participant A as Agents
    participant E as Engine
    loop every 0.1 seconds
        loop 0.5, 1, 5, 20 or 50 ticks on average
            S->>M: step()
            M->>A: 1. messages of the previous tick
            M->>A: 2. perceive(): all see the same instant
            M->>A: 3. act(): one at a time, in random order
            A->>E: requests: trips, docking, digging
            Note over M: 4. faults of the batteries, if they are on
            M->>E: 5. step(): moves the ships
            E-->>M: events
            M->>A: 6. events, read in the next tick
            Note over M: 7. energy of the ring to the warehouses,<br/>metrics every 50 ticks
        end
        S->>B: events, routes and messages of each tick, then one snapshot
    end
    Note over B: World finds the positions between<br/>the last two snapshots, Scene draws them
```

`Session` does nothing in pause, or while no browser is connected. A message sent in one tick arrives in the next, and an agent reads an event of the engine one tick later. Celestial bodies do not travel over the network: the browser computes their orbits with the same formulas as the engine.

## Parameters and scenarios

159 values can be changed, all in `hive_orbit/settings/`. Each one is declared once, with default, limits and unit:

```python
dig_rate: float = number(0.01, 0.0001, 1, "cargo/tick")
```

A parameter is known by its path, such as `mining.dig_rate`. The groups are immutable dataclasses, collected in `Settings`:

| Group | Parameters | Subject |
| --- | --- | --- |
| `asteroids` | 18 | Number, size, spectral classes and grade of the deposits |
| `mining` | 2 | Speed and energy of digging |
| `ships` | 19 | Mass, hold, thrust and battery of the hulls; radio, transfers, faults |
| `ring` | 4 | Energy of the collectors and how it is divided |
| `stations` | 33 | Terminals, costs, times, levels, new stations |
| `behaviour` | 83 | Thresholds, margins and waiting times with which the agents decide |

The final value comes from three steps, each of which prevails over the one before:

1. the default in the code;
2. the entry `"settings"` in the file of the world;
3. the changes made on the setup page or with `--set`.

An unknown path or a value out of its limits raises `InvalidSetting` before the simulation starts. The size of the hulls is not a parameter: it comes from the drawings, and is in `SHAPES`, in `physics/scenario.py`.

### The file of a world

Each file in `scenarios/` describes a world at scale 1:

| Field | Contents |
| --- | --- |
| `world_scale`, `min_world_scale` | Default and smallest scale |
| `boundary` | Radius beyond which a ship is lost |
| `bodies` | Star, planets, moons and first station, with `parent` and `orbit` |
| `more_stations` | Places for the other stations at the start |
| `belts` | Asteroid belts, generated from the seed |
| `ring` | Central body, radius and slots of the Dyson ring |
| `ships`, `stock` | Fleet and resources at the start |
| `settings` | Only the parameters that differ from the defaults |

In both worlds the ships start in the waiting area of the station. A ship can also start from an `orbit` around its `parent`.

`base` has a star and a station. `planetary` has a star, five planets and three moons, with the station in orbit around Earth, and needs a scale of 6 at least.

`world_scale` enlarges everything except ships and stations. Lengths grow by a factor *k*, gravitational masses by *k*³ and accelerations by *k*, so periods, travel times and energy budgets stay the same.

## Physics engine

The `physics` package moves bodies and ships in two dimensions and enforces the physical limits: energy, places taken, contacts. Everybody else only goes through the class `Engine`. The [README](../README.md#sending-a-ship-somewhere) has an example for each operation.

### Modules

| Module | Task |
| --- | --- |
| `engine` | Public interface and simulation step |
| `world`, `ships` | Shared state; the ships are parallel NumPy arrays, with one row each |
| `scenario` | Builds the world from file, parameters and seed |
| `orders` | Carries out the requests: departures, dockings, exchanges, constructions |
| `space/` | Keplerian orbits, gravity, integrator, surface of the asteroids |
| `places/` | Waiting and docking at the stations, Dyson ring, place for a new station |
| `flight/` | Routes, guidance, right of way, contacts, arrivals, and the loops compiled by Numba |

### Simulation step

`Engine.step()` goes through these steps and returns the list of the events:

1. The ships that wait at the stations move forward to the free places.
2. `Control` computes the thrust of each ship: it follows the plan, avoids the other ships, and brakes if the energy is not enough. The energy used is taken off.
3. The Verlet integrator updates position and velocity of the ships in flight, with more substeps (up to 64) where gravity changes quickly.
4. The tick grows by one, and the ships at rest follow the body they are beside.
5. `Contacts` separates the hulls that touch.
6. `arrivals` ends the trips that are over; `losses` records impacts and ships that leave the world.
7. The collectors open, and the energy gathered by the ring is added up.

### Bodies and orbits

Stars, planets, moons, asteroids and stations follow analytic orbits: their position at any future tick is known without simulating. Bodies do not disturb each other, while ships feel the gravity of all those that have a mass.

### Trips

A route is a cubic curve that reaches its target with the same velocity as the target, plus up to six detours around obstacles. Duration and energy are known before the departure, so an agent can compare several trips and choose.

```python
trip = engine.estimate_trip(ship, target, pace=0.4)  # plans, without leaving
trip.duration, trip.energy
engine.start(trip)                                   # leaves, in the same tick as the estimate
```

`pace` is the share of the thrust to use, above 0 and up to 1: a slower trip costs less. Both calls return `None` if at that moment there is no route or the place is taken. A place is reserved from the departure, not from the arrival.

### Public interface

| Methods of `Engine` | Effect |
| --- | --- |
| `estimate_trip`, `estimate_meeting`, `estimate_slot` | Estimate a trip to a body, a ship or a slot of the ring |
| `go_to`, `meet`, `go_to_slot` | Estimate and departure together |
| `dock` | From the waiting area to a terminal |
| `dig`, `unload`, `recharge` | Digging, unloading and recharging, for a given amount |
| `exchange` | Exchange of energy and cargo between two ships side by side |
| `build`, `upgrade` | A new ship in a bay; a station to its next level |
| `find_place`, `add_site`, `open_site` | Find, reserve and open a new station |
| `neighbors`, `queue`, `cargo`, `power` | Read the state |
| `step` | Advance by one tick |

The engine does not decide who goes first: it grants a free place to the first ship that asks.

### States of a ship

These are the physical states. Those of the decisions are something else: they are in `State`, in `agents/ships/ship.py`.

| Code | `ShipStatus` | Meaning |
| --- | --- | --- |
| 0 | `IN_FLIGHT` | In flight |
| 1 | `LOST` | Out of the world, or fallen on a body |
| 2 | `PARKED` | At rest beside a body or a ship |
| 3 | `DOCKED` | At a terminal or in a bay |
| 4 | `BRAKING` | Emergency braking into a circular orbit |
| 5 | `DERELICT` | Derelict, without enough energy |
| 6 | `INSTALLED` | Collector in its slot |
| 7 | `FOUNDED` | Has become a station |

### Events

Each event has tick, kind, ship (-1 if none) and data.

| Subject | Kinds |
| --- | --- |
| Trips | `arrival`, `docking`, `meeting`, `partner_left` |
| Exchanges | `transfer` (with a ship on an asteroid), `exchange` (with a derelict) |
| Constructions | `built`, `installed`, `opened`, `upgraded`, `founded` |
| Incidents | `contact`, `braking`, `derelict`, `impact`, `left_world` |

### Stations

Around each station there are 48 waiting places, on three rings of 16. The places of terminals and bays depend on the level and are in `LEVELS`, in `places/docking.py`, in the same scale as the drawings.

| Level | Terminals | Bays |
| --- | --- | --- |
| 1 | 2 | 1 |
| 2 | 4 | 2 |
| 3 | 6 | 4 |

## Agents and simulation

The `agents` package holds the decisions, `simulation` sets them in motion.

### Classes of the agents

```mermaid
classDiagram
    direction TB
    class FipaAgent["FipaAgent (mesa.Agent)"] {
        name, mail
        send(), reply()
        perceive(), act()
    }
    class ShipAgent {
        state, beliefs
        trips, way home
        call for help
    }
    class Station {
        warehouse
        need()
    }
    FipaAgent <|-- ShipAgent
    FipaAgent <|-- Station
    ShipAgent <|-- Miner
    ShipAgent <|-- Hauler
    ShipAgent <|-- Collector
    ShipAgent <|-- Founder
    Station *-- Terminals : who docks
    Station *-- Production : what to build
    Station *-- Upgrading : its level
    Station *-- Founding : new stations
    Station *-- Arcs : arcs of the ring
```

The name of a ship is its hull and a number, counted from 1, such as `miner-3`. A station has the name of its celestial body.

### Messages

| Module of `agents/messages/` | Task |
| --- | --- |
| `acl` | Structure of a FIPA-ACL message, communicative acts, protocols |
| `ontology` | The contents allowed; `decode` refuses everything else |
| `network` | Delivery at the next tick, only within radio range or between stations |
| `contract_net` | The side that opens a Contract Net and chooses the offer |

### Simulation

| Module of `simulation/` | Task |
| --- | --- |
| `model` | `HiveOrbit`, the Mesa model: creates everything and advances by one tick |
| `environment` | Deposits, beacons, marks of the Haulers, what the cargo is made of, warehouses. It decides nothing |
| `energy` | Rules to divide the energy of the ring among the stations |
| `metrics` | Measures taken every 50 ticks, none of which the agents can see |
| `state` | Turns a whole simulation into bytes and back |
| `__main__` | Experiments from the command line, one process per seed |

An agent acts on the physical world through `Engine` and `Environment`. `Environment` adds the materials to the physics: `dig`, `exchange`, `unload` and `recharge` call the method of the engine with the same name and update the amounts of metal and silicate.

There are 32 metrics for the whole simulation, tick included, and 10 columns for each station. `REPORTERS` and `STATION_COLUMNS`, in `metrics`, have the full list.

## Server

The server holds one simulation at a time and shows the same one to all the browsers. It only listens on `127.0.0.1`, without authentication. When `web/dist` exists, it serves the compiled interface too.

| Module of `server/` | Task |
| --- | --- |
| `app` | FastAPI: routes, 10 Hz loop, sending to the browsers |
| `lobby` | Goes from the setup page to the simulation and back |
| `session` | Simulation under way, commands, and the messages that describe it |
| `setup` | Initial parameters and their checks |
| `saves` | Scenarios saved in `saves/` |
| `session_file` | Writes and reads `.hive` files |

### Routes

| Route | Answer |
| --- | --- |
| `WS /ws` | Commands in, state out |
| `GET /session` | `.hive` file of the simulation under way; the tick is in the `X-Tick` header |
| `POST /session` | Loads a `.hive` file and answers 204. It needs `Content-Type: application/zip`, 256 MiB at most |
| `GET /statistics` | JSON with all the measures, events and parameters, used for the report |
| `GET /` | Files of the interface |

On an error, routes answer 400 with `{"type": "error", "code": "…"}`. On the WebSocket the same object goes only to the browser that has sent the command.

### Commands of the browser

| Command | Fields | Effect |
| --- | --- | --- |
| `start` | `setup` | Starts a simulation |
| `pause` | `value`: true or false | Stops or resumes |
| `speed` | `value`: 0.5, 1, 5, 20 or 50 | Ticks for each cycle of 0.1 seconds |
| `exit` |  | Ends the simulation and goes back to the setup page |
| `save` | `setup` | Saves a scenario, in place of the one with the same name if there is one |
| `delete` | `id` | Deletes a saved scenario |

### Messages of the server

| Type | When | Contents |
| --- | --- | --- |
| `setup` | No simulation under way | Worlds with parameters and limits, saved scenarios |
| `saves` | After `save` or `delete` | Saved scenarios |
| `init` | Start, or a new connection | Bodies with their orbits, ships, ring, speeds allowed |
| `snapshot` | End of each cycle that advances; after `pause` and `speed` | State of ships and stations, energy |
| `ship`, `body` | A ship is built; a body appears or changes | Description of the new element |
| `route` | A ship leaves | Planned path, up to 48 points |
| `event` | Event of the engine | Tick, kind, ship, data |
| `message` | Delivery of a message between agents | FIPA-ACL message with the names of the standard |
| `beacon` | A Miner writes on a beacon | Grade, share left, cargo that waits |
| `mark` | A Hauler that waits at an asteroid leaves a mark | Asteroid, tick |
| `ring` | The ring changes | Who is in each slot, arcs reserved |
| `stats` | New measures | Rows of the statistics from an index on |
| `error` | Invalid command | Code of the error |

In the `snapshot` each ship is a compact row. The order of its fields is in `shipFields`, inside `init`. A real example, cut down to one ship:

```json
{"type": "snapshot", "tick": 10567, "paused": true, "speed": 1,
 "ships": [[0, -597.55149, -56.84187, 1.26395, 0.38732, 16.67149,
            0, 0.6441, 1.0, -1, 0.0, -1, "homeward"]],
 "harvested": 347.265, "power": 0.0832,
 "stations": [{"body": 1, "metal": 14.015, "silicate": 0.517,
               "energy": 19.11, "goal": "collector", "works": [], "refit": null}]}
```

The fields of a ship are, in order: `id`, `x`, `y`, `vx`, `vy`, `heading`, `status`, `energy`, `load`, `body`, `opening`, `partner`, `state`. Energy and load go from 0 to 1.

### Version of the protocol

`PROTOCOL_VERSION`, now 16, is declared in `server/session.py` and in `web/src/protocol.ts`. The two must grow together: if they differ, the interface asks to be compiled again.

## Web interface

![The map up close: ships around a MegaStation of level 2, with the fleet on the left, the window of the station and its messages on the right](images/station.webp)

`App.tsx` receives the messages of the server and hands them out. What changes quickly, such as positions and routes, is in the class `World`; React only handles pages and panels. The [README](../README.md#in-the-browser) says what each page is for.

| Module of `web/src/` | Task |
| --- | --- |
| `connection.ts`, `protocol.ts` | WebSocket, with a new attempt every second; types of all the messages |
| `world.ts`, `orbits.ts` | Last two snapshots, Hermite interpolation, orbits of the bodies |
| `scene.ts` | PixiJS map: zoom, selection, routes, messages, ring |
| `sprites.ts`, `motion.ts`, `opening.ts` | From SVG drawings to textures, animations of their parts |
| `soundscape.ts`, `player.ts`, `sounds.ts` | Which sounds are heard, how they are played, their list |
| `ui/` | Map with its panels, statistics, ring, report, top bar |
| `ui/setup/` | Setup page with its four tabs |
| `setup.ts`, `parameters.ts`, `catalog.ts` | Rules of the setup page and place of each parameter |
| `files.ts`, `report.ts` | Files to download and load, data of the report |
| `i18n/` | Texts, for now only in English |

### Drawings and animations

Ships are drawn with the same proportions as in the engine. From afar, or while a drawing loads, the map shows an icon. A whole drawing starts from a texture 512 pixels wide, and is drawn again at 1024 or 2048 when it grows on screen.

The opening of panels, drills and founders follows the engine. Flames, lights and turning parts are only decoration: they are listed in `motion.ts` and can be turned off.

### Preferences

Language, animations and volumes stay in the browser, in `localStorage`, under the keys `hive-orbit.locale`, `hive-orbit.animations` and `hive-orbit.sound`. They do not touch the simulation.

## Files and formats

There are three kinds of file: a scenario only holds the initial parameters, a `.hive` file a simulation under way, a report the results.

| File | Format | Where it is | Opens again with |
| --- | --- | --- | --- |
| Scenario | JSON | `saves/` on the server, or downloaded | Any version that accepts those values |
| Simulation | `.hive`, which is a zip | Downloaded | The same version of the simulator |
| Report | HTML, with two CSV files inside | Downloaded | Any browser |

### Scenario

`settings` only holds what differs from the world:

```json
{
  "name": "", "world": "base", "seed": 1, "worldScale": 8.0, "stations": 1,
  "ships": {"miner": 10, "hauler": 14},
  "stock": {"metal": 6.0, "silicate": 10.0, "energy": 150.0},
  "slots": 120,
  "settings": {"ships.fault_rate": 0.0003}
}
```

### Saved simulation

A `.hive` file has two entries: `session.json`, readable, with version, tick, speed and scenario, and `state`, the model serialized with pickle. Once loaded, the simulation is in pause. Then it goes on as if it had never stopped, faults and random choices included.

An ordinary pickle can run code when it is read. `load_state` only accepts the classes that a simulation is made of, and refuses everything else.

The version joins `STATE_VERSION` and the version of Mesa. A file with another version is refused with the code `other_version`.

### Report and CSV

The browser composes the report with the data of `GET /statistics`: final values, charts, stations, messages, events and parameters changed. Every 50 ticks, one CSV has a row for the whole simulation, the other a row for each station.

## Running it

The [README](../README.md#getting-started) has the installation. The server accepts these options:

| Option | Default | Effect |
| --- | --- | --- |
| `--scenario` | `base` | World shown at first |
| `--seed` | 1 | Random seed |
| `--world-scale` | that of the world | Scale of the world |
| `--stations` | 1 | Stations at the start |
| `--fault-rate` | 0 | Chance per tick that a ship on a trip has a fault |
| `--port` | 8000 | Port |

To work on the interface, leave the server on and start `npm --prefix web run dev`: Vite forwards `/ws`, `/session` and `/statistics` to port 8000.

### Experiments without the interface

```sh
python -m hive_orbit.simulation --seeds 1-6 --ticks 10000 --csv results.csv
python -m hive_orbit.simulation --stations 3 --set stations.shared_stock=true
python -m hive_orbit.simulation --list
```

The first command runs six simulations in parallel, prints a line for each seed and the mean, and writes the metrics to the CSV. `--set` changes a parameter, `--stock` the initial resources, and `--list` shows all the parameters with their limits.

### Drawings and sounds

SVG and MP3 files are made by scripts: change the script, not the file.

| Command | It needs | Result |
| --- | --- | --- |
| `python art/make_all.py` | `pip install -e ".[art]"` | Drawings in `web/src/art/`, and outlines of the asteroids for the engine |
| `python sound/make_effects.py` | `pip install -e ".[sound]"`, ffmpeg | Effects in `web/src/sound/` |
| `python sound/make_music.py` | the same | The six layers of the music |

## Tests and checks

| Command | What it checks |
| --- | --- |
| `pytest` | Engine, agents, stations, server, saved files, structure of the drawings. It takes a few minutes |
| `npm --prefix web test` | Orbits, setup page, statistics, report, animations, sounds |
| `npm --prefix web run build` | TypeScript types and compilation |
| `python -m tests.trace_engine` | Fingerprint of nine whole simulations |
| `python -m tests.generate_web_orbits` | Writes again the reference data of the web tests |

`trace_engine` is for refactoring: the fingerprints before and after must be the same. Compare them on the same machine, because elsewhere the last decimal digits can change.

Some tests keep the two halves of the system aligned:

- the orbits computed by the browser and those of the engine;
- the parameters of the simulator and those on the setup page;
- the attributes of the saved classes and `STATE_VERSION`;
- the sounds in the list and the files.

## Extending the system

| To add | Change |
| --- | --- |
| A parameter | `settings/`, then `web/src/catalog.ts` and `web/src/i18n/en.ts`; at last run `tests.generate_web_orbits` |
| A world | A file in `scenarios/`; its name on screen goes in `web/src/i18n/en.ts` |
| A planet or a moon | `bodies` in the file of the world, with `parent` and `orbit` |
| A language | A copy of `en.ts`, listed in `web/src/i18n/index.ts` |
| A message between agents | `agents/messages/ontology.py`, the agent that handles it, the types in `web/src/protocol.ts` |
| A message between server and browser | `server/session.py` and `web/src/protocol.ts`, with a higher version of the protocol |
| An animation | A line in `web/src/motion.ts` |
| A sound | `EFFECTS` in `sound/make_effects.py`, `sounds.ts` and `soundscape.ts` |

If an attribute of a saved class changes, `STATE_VERSION` in `simulation/state.py` must increase: a test fails until it does.

## Known limits

- **One simulation per server.** Anybody connected can pause it, change its speed or end it.
- **Local use only.** There are no users and no permissions.
- **Computation and network in the same process.** A cycle longer than 0.1 seconds delays the snapshot, so at 50× the real speed can be lower than the one chosen.
- **It runs from the repository.** `scenarios/`, `saves/` and `web/dist` are looked for beside the code, which is why the installation is editable (`pip install -e`).
- **Four stations at most**, with 40 initial ships each.
- **`.hive` files do not go from one version to another.** To keep the results, export the report too.

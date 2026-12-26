<p align="center">
  <img src="web/src/logo.svg" alt="Hive-Orbit logo" width="160">
</p>

# Hive-Orbit

Project for the course "Artificial And Swarm Intelligence"

Multi-agent simulation in space: autonomous ships mine asteroids and build a Dyson swarm, with no central coordinator.

Miners look for ore, Haulers collect it, and the MegaStations turn it into collectors for the Dyson ring. Each one decides by itself and talks to the others with FIPA-ACL messages. A physics engine moves everything: orbits, gravity, guidance, docking, landing. The browser shows it on a map.

![The map during a simulation: the ships, their routes and their messages between the asteroid belt, the MegaStation and the Dyson ring around the star](docs/images/map.webp)

The [documentation](docs/README.md) goes deeper into [the swarm](docs/swarm.md), with its agents, state machines and messages, and into [the software](docs/software.md).

## Getting started

You need Python 3.12 or later and Node 22.18 or later.

```sh
python -m venv .venv
source .venv/bin/activate        # on Windows: .venv\Scripts\activate
pip install -e ".[server,dev]"
npm --prefix web ci
npm --prefix web run build
python -m hive_orbit.server
```

The first run takes a few seconds more: Numba compiles the heaviest loops of the engine and keeps the result.

Then open http://localhost:8000, set up a simulation and start it. `--scenario`, `--stations`, `--world-scale` and `--seed` change what the setup page shows first. `--fault-rate 0.0003` breaks a battery now and then, so that there are derelicts to recover.

To work on the interface, keep `python -m hive_orbit.server` running and start `npm --prefix web run dev`.

## Structure

| Folder | Contents |
| --- | --- |
| `hive_orbit/` | the simulator, in Python: see below |
| `scenarios/` | the worlds, in JSON |
| `saves/` | the scenarios saved from the browser, not in the repository |
| `web/` | map in PixiJS, pages and panels in React |
| `web/src/i18n/` | texts of the interface |
| `web/src/art/` | drawings of ships, stations and celestial bodies, in SVG |
| `web/src/sound/` | music and sound effects, in MP3 |
| `docs/` | [documentation](docs/README.md) of the swarm and of the software |
| `art/` | scripts that make the drawings, and [how to animate them](art/README.md) |
| `sound/` | scripts that make [music and sounds](sound/README.md) |
| `tests/` | tests of the simulator and the drawings |

Inside `hive_orbit/`:

| Package | Contents |
| --- | --- |
| `settings` | every parameter, with its limits. It depends on nothing else |
| `physics` | the engine. It depends only on the settings, numpy and Numba, and knows nothing about the agents |
| `agents` | who decides: ships and stations, and the messages between them |
| `simulation` | a whole simulation: the Mesa model, what the agents act on, the metrics, the experiments |
| `server` | FastAPI and WebSocket: the setup page, the saved scenarios, the simulation under way and its file |

Inside `physics/`:

| Module | Contents |
| --- | --- |
| `engine` | what agents and server use |
| `scenario`, `ships`, `world` | a world, from its file and the settings, the arrays of the ships, the state that all the modules share |
| `orders` | what ships are told to do |
| `space/` | `orbits`, `geometry`, `bodies`, `integrator`: celestial bodies and gravity. `ground`: surface of the asteroids, places to land |
| `places/` | `docking`: around a station. `swarm`: the Dyson ring. `founding`: where one more station can go |
| `flight/` | `guidance`: search of a route. `legs`, `planning`, `arrivals`: a trip from the estimate to its end. `control`, `motion`, `traffic`, `contacts`: what moves the ships at each tick. `kernels`: the heaviest loops, compiled by Numba |

Inside `agents/`:

| Module | Contents |
| --- | --- |
| `agent` | what all agents have in common |
| `messages/` | `acl`, `ontology`: FIPA-ACL messages, and what they can be about. `network`: short-range radio, and the bridges between the stations. `contract_net`: who calls for proposals and chooses one |
| `ships/` | `ship`: what all ships have in common. `miner`, `hauler`, `collector`, `founder` |
| `stations/` | `station`: the MegaStation. `terminals`: who docks next. `production`: what it builds. `upgrading`: its levels. `founding`: new stations. `arcs`: how the stations share the Dyson ring |

Inside `simulation/`, `model` is the Mesa model, `environment` holds deposits, beacons and warehouses, `energy` is how the stations divide what the ring gathers, `metrics` is what is measured, and `state` turns a whole simulation into bytes and back.

`python -m tests.trace_engine` prints a fingerprint of some whole simulations: a refactoring must not change it.

## In the browser

The setup page comes first. A scenario starts from a world, and four tabs hold what it can change there. Each tab says how many values are not those of the world, and "Reset all" brings them back.

| Tab | What it changes |
| --- | --- |
| General | ships and resources at the start, world scale, seed, slots of the Dyson ring |
| Stations | how many there are at the start, their initial and highest level, whether they found others and up to how many |
| Asteroids | how many they are, how large, how much ore they have and of what. The preview compares it with what the ring takes |
| Advanced | all the other [parameters](#parameters), by subject, with a search. Each one that has changed can go back to its value |

- **Scenarios**: "Save scenario" keeps the parameters on the server, in `saves/`. "Export scenario" and "Load scenario" move them to another computer. They hold the initial parameters, not a simulation under way. A file with a value out of its limits is not read.
- **Ships**: each station has room for 40 at the start.
- **Slots**: from 12 to as many as stand side by side, which depends on the world scale: 120 at 1× in `base`, 960 at 8×.

Then the simulation has three views. The server runs one simulation at a time: all the browsers see the same one, and "Exit", under the gear, ends it after a confirmation. "Animations", there too, turns the animations of the drawings on and off: the choice stays in the browser and does not touch the simulation. So do "Sound" and the volumes of music and effects.

| View | What it shows |
| --- | --- |
| Map | the world, with the fleet by kind and the messages between the agents. Both panels close. A click on a ship, a station or an asteroid opens a window about it, and the pin keeps that window open |
| Statistics | charts and tables over the ticks. Of the simulation: energy, ships, ore mined, collectors. Of each station: queue, stock, ships built |
| Dyson ring | the ring, still. Each slot has the colour of the station that built its collector: lit if the collector is there, dark if it is on its way or the slot is reserved |

### Saving a simulation

"Save simulation", under the gear, downloads a `.hive` file with the simulation as it is at that tick. "Load simulation", there and on the setup page, goes on from that file, in pause. The simulation then does exactly what it would have done without stopping, faults and random choices included. The one that was under way is lost, unless it has been saved too: the page asks for a confirmation first.

- **What it holds**: everything, from the ships on their way to the messages not yet delivered and the statistics since the start. The panel of the messages starts empty, as it does when the page is opened again.
- **From other people**: the server only accepts the classes that a simulation is made of, and never runs code from a file.
- **Versions**: a file goes on only with the version of the simulator that saved it. When a class of `physics`, `agents`, `simulation` or `settings` changes its attributes, `STATE_VERSION` in `hive_orbit/simulation/state.py` has to increase: a test says when. So export the report too, because that one always opens.

### Report

"Export report", in the statistics, downloads the results of the simulation as a page that opens in any browser, without the simulator, and prints well: charts and final values, all the measures, each station, messages, events, and every parameter with what has changed. Its two links give all the numbers in CSV, one row every 50 ticks, for a spreadsheet. For the report of a saved simulation, load it and export.

## Agents

At each tick the messages of the last one are delivered, all agents perceive the same instant, then they act in random order, and at last the engine moves the ships. Nobody gives orders, and nobody sees the whole.

| Agent | What it does |
| --- | --- |
| Miner | explores or goes back to a site it knows, with a probability that grows with the richest one it knows. It digs, calls a Hauler before its hold is full, and leaves when the site is poor in comparison with the others it knows |
| Hauler | waits where it has heard of cargo, or near rich asteroids when the news is weak, and prefers those where no other Hauler has been lately. It answers the calls with an offer or a reason to refuse, and helps the ships without energy when it is worth it: it takes their cargo or, if its own hold is full, hands over part of it and goes on collecting |
| MegaStation | manages only what it owns: it assigns its terminals and chooses what to build, with a response threshold for each kind of ship. A long queue holds back new ships, and the energy for a collector comes before the recharges. It only thinks of a Miner, a Hauler or something larger while it has the energy for it, and drops that goal if the energy goes elsewhere: a collector costs little and brings more, so it is always possible. A ship takes `stations.build_time` ticks, 40, and the next one can start as soon as it has left the bay. It can also save for its next level. With the other stations it agrees on the arc of the ring for its next collector |
| Collector | chooses a slot, better if beside other collectors, and stays there. With more than one station, it chooses in the arc that they have agreed on |
| Founder | goes to the place that its station has told it, and opens into a new station |

What they say follows four FIPA standards: ACL messages ([SC00061G](http://www.fipa.org/specs/fipa00061/)), Contract Net ([SC00029H](http://www.fipa.org/specs/fipa00029/)), Request ([SC00026H](http://www.fipa.org/specs/fipa00026/)) and Propose ([SC00036H](http://www.fipa.org/specs/fipa00036/)).

| Conversation | Messages |
| --- | --- |
| transport of cargo, rescue | `cfp`, then `propose` or `refuse`, then `accept-proposal` or `reject-proposal`, then `inform` or `failure`; `cancel` if it is no longer needed |
| a terminal at the station | `request`, `agree`, then `inform` with the terminal, or `failure` |
| an arc of the ring, between stations | `propose`, then `accept-proposal` or `reject-proposal`, then `inform` when the collector has left; `cancel` if the station gives up |
| news | `inform`: what the station needs, how long its queue is and how many terminals it has, the sites and the marks known by the ships that wait there, and which station is founding another |

Agents also talk without messages, as ants do: a Miner writes how rich its site is on a beacon, which stays there for whoever passes by. A Hauler that waits at an asteroid leaves a mark, which says the opposite: do not come here.

- **Why two signs**: beacons alone draw all the Haulers to the same few asteroids. Some ants solve this in the same way: Pharaoh's ants also have a pheromone that repels, for the trails that are not worth following ([Robinson et al., 2005](https://doi.org/10.1038/438442a)).
- **The mark evaporates**: an asteroid loses almost all its appeal when the mark is fresh, and has 63% of it back after `behaviour.news.mark_lifetime` ticks, 800. The Hauler renews it while it waits.
- **Not everybody follows**: the chance that a Hauler follows the news of cargo is s²/(s² + θ²). The sign s is the strongest one it knows, as a share of the hold of a Miner: it fades with the age of the news and under a fresh mark. The threshold θ is different for each Hauler (`behaviour.hauler.follow_threshold`), so they do not all make the same choice.

`--set behaviour.news.marks=false` takes the marks away.

A message only reaches those within `ships.communication_radius`, one tick later, and the sender does not know who has heard it. Only the stations have bridges that reach each other from any distance.

Rich deposits are rare (`asteroids.rarity`), so it pays to share the news about them.

On the map a line joins those who are talking. The panel of the messages shows the latest ones, or those of the ship or station you select, and its menu filters them by type.

## Levels of a station

A MegaStation starts at level 1 (`stations.first_level`) and can reach level 3 (`stations.last_level`). It decides by itself, and pays with what it owns.

| Level | Terminals | Bays | Material from a unit of ore | Cost: metal, silicate, energy |
| --- | --- | --- | --- | --- |
| 1 | 2 | 1 | 1 | |
| 2 | 4 | 2 | 1.25 | 8, 8, 15 |
| 3 | 6 | 4 | 1.5 | 12, 12, 25 |

- **Why**: an upgrade is an investment. The station knows how much ore has arrived lately, so it knows how much more material the better furnaces would make, and in how long they would pay for themselves. The shorter that time, the more often the upgrade wins over the ships that it could build: at 4,000 ticks its response is one half, as `behaviour.station.thresholds.upgrade` says.
- **When not**: if the station lacks the energy, because while it saves for an upgrade it builds no collectors; if the ring has too few free slots for the material to be worth it; soon after another upgrade.
- **How**: the parts take `stations.upgrade_time` ticks in a bay, while the rest of the station works. Then it closes: it calls no ship to its terminals and builds nothing, the last ships leave, and in `stations.refit_time` ticks it has its new shape.
- **Then**: a ship can be built in each bay, and the news of the station say how many terminals it has, so the ships can tell how long its queue will take. At level 3 it starts to think of other stations.

If the two levels are the same there are no upgrades: `--set stations.last_level=1` keeps every station at level 1. Stations founded later always begin at level 1.

## More than one station

The setup page, or `--stations`, sets how many MegaStations there are: up to four, in the places that the scenario lists under `more_stations`. They share the initial ships, while each one starts with the whole initial stock: with more stations there is more of it in all. With `stations.shared_stock=true`, the switch under the initial resources, they divide it in equal parts: a simulation with more stations does not start richer, so the two can be compared.

- **Ships** belong to no station. Each one goes where it expects to be served first: the time of the trip, plus the queue in the latest news it has, shared between the terminals.
- **Energy** of the ring goes to all the stations in equal parts. With `ring.shared=false`, each one only has what its own collectors gather: until it has one, a station builds nothing else and keeps the energy for it from the recharges. Each station has its own warehouse for the rest.
- **Slots**: before it builds a collector, a station proposes an arc of `behaviour.arcs.slots` slots to the others, who refuse if it overlaps with their own. If two propose the same slots in the same tick, the one that has built fewer collectors comes first, then the name decides. An arc is for one collector, because the ring turns faster than the stations and no part of it stays near any of them.
- With one station there is nobody to agree with, and the collector chooses in the whole ring.

### New stations

A station can found another during the simulation, up to `stations.most_stations`, four with the first ones. It decides by itself, because it pays by itself.

- **When**: first it becomes as large as it can. Once it is at the last level and has the energy, a founder competes with the ships it could build while the terminals are busy: on average, the ships at the terminals or in the queue must be at least `behaviour.station.founding_load` of the terminals, 75%. Where all the stations stay at level 1, it does so when its queue stays above `behaviour.station.founding_queue` ships, and wins more often as the queue grows. It costs 13 of metal, 15 of silicate and 37 of energy in `base`: 1, 3 and 20 of them are for the new station.
- **Where**: on the inner edge of the asteroid belt, as far as possible from the other stations. Asteroids cross every orbit inside the belt. If a planet is too near to that edge, the place is on the other side of the planet. If nothing is free, as in a small world, no station is founded. The place is reserved as soon as the work starts, and the routes of the ships avoid it.
- **How**: the founder goes there, opens in `stations.unfolding` ticks and becomes a station: on the map, the station grows around its core. Its warehouse has only what the founder has brought: energy, and the materials for `stations.founding_collectors` collectors, at least one. It starts by building a collector, and from then on it is like the others.
- **Who knows**: the other stations hear of it at once and wait `behaviour.station.founding_pause` ticks before they think of another one. Ships only learn of it from the news of its needs, which they pass on.

`--set stations.founding=false` keeps the initial stations only.

## Experiments

```sh
python -m hive_orbit.simulation --seeds 1-6 --ticks 10000                       # one line for each seed, and the mean
python -m hive_orbit.simulation --set behaviour.contracts.transport=false --csv no-transport.csv    # the same without the Contract Net
python -m hive_orbit.simulation --stations 3                                    # with three stations
python -m hive_orbit.simulation --stations 3 --set stations.shared_stock=true   # the same, with the initial stock of one
```

`--set` changes a parameter, and `--list` shows them all with their limits. `--stock energy=300` changes what each station owns at the start, or all of them together with `stations.shared_stock=true`. The CSV holds the metrics every 50 ticks. The same seed always gives the same simulation.

## Parameters

Every number that can be changed is in `hive_orbit/settings/`, declared once with its default and its limits:

```python
dig_rate: float = number(0.01, 0.0001, 1, "cargo/tick")
```

| Module | Contents |
| --- | --- |
| `asteroids` | how many they are, how large, what they are made of; how fast Miners dig and what it costs |
| `ships` | mass, hold, thrust and battery of each hull; radio, transfer of energy, faults |
| `ring` | the energy of the collectors |
| `stations` | speed of the terminals, costs, building time, levels, new stations |
| `behaviour` | how the agents decide: thresholds, margins, patience, contracts |
| `fields` | how a parameter is declared and checked |
| `worlds` | the files of `scenarios/` |

- A parameter is known by its path, such as `mining.dig_rate` or `behaviour.miner.poor`. In the code of an agent, that is `self.settings.mining.dig_rate` and `self.behaviour.miner.poor`.
- A scenario file lists under `"settings"` only what differs from the defaults. A scenario saved from the browser does the same with the world it starts from.
- A value out of its limits is refused, before the simulation starts.
- A new parameter also needs a place on the setup page, in `web/src/catalog.ts`, and a name in `web/src/i18n/en.ts`. After `python -m tests.generate_web_orbits`, which updates the worlds of the web tests, those tests find what is missing.
- What comes from the drawings, such as the size of a hull, is not here: another value would break the docking.

## Proportions

Lengths are in units of 1,000 Orbit ship units: a Hauler is 1.22 long and the MegaStation about 5.5, or 7.1 at level 3.

`world_scale` in a scenario enlarges everything except ships and stations: bodies, orbits, boundary and Dyson ring. With the default of 8, Earth has a radius of 32. Periods stay the same: masses, thrust and communication radius are scaled to match, so travel times and energy budgets do not change.

Ships need room to queue at the station, so a scenario can set `min_world_scale`: 6 for `planetary`, where the station orbits Earth.

To try other values, use the setup page or `python -m hive_orbit.server --world-scale 16`.

## Sending a ship somewhere

```python
trip = engine.estimate_trip(ship, target, pace=0.4)  # plans without leaving
trip.duration, trip.energy
engine.go_to(ship, target, pace=0.4)                 # leaves
```

- `target` is the index of an asteroid or a station. The ship stops beside it and then moves with it.
- An asteroid has few mining sites, `engine.sites(asteroid)`. Only the ships that land take one: a Hauler can wait there in any case.
- `pace` is the share of the thrust to use, from 0 to 1. Slower trips cost less energy.
- The path goes around stars, planets, moons and asteroids, wherever they will be during the trip. Both calls return `None` when no route exists at that moment, for example because another asteroid covers the target. A ship that leaves an asteroid stays clear of the others that wait there, if needed by climbing over them.
- Ships keep clear of each other by themselves: each one looks 40 ticks ahead and moves aside a little. This costs time and energy. Hulls that still touch never overlap, and a `contact` event reports it.

## Landing

A hull with a `landing_height` in `SHAPES`, in `physics/scenario.py`, such as the Miner, lands on asteroids. Nothing else to ask: `go_to` ends on the ground, with the drill against the rock, and the next trip starts from there. The other hulls stop above the surface.

- The ship comes down along a reserved lane, on ground flat enough for its legs, and points its nose straight at it. Going down and up costs energy, already in the estimate of the trip.
- The `arrival` event comes at touchdown. The legs are out by then, and the drill comes out after it.
- Asteroids turn once per orbit and always show the same side to the star. Ships on them or beside them turn with them.
- The surface is the one of the drawings: `art/make_outlines.py` measures it and writes `hive_orbit/physics/space/outlines.json`.

## Cargo transfer

A Hauler collects the cargo of a Miner on its asteroid, without taking a mining site:

```python
trip = engine.estimate_meeting(hauler, miner, pace=0.6)
engine.meet(hauler, miner, pace=0.6)                 # raises a `meeting` event on arrival
engine.exchange(hauler, miner, energy=0, cargo=1.5)  # raises a `transfer` event
```

- The Hauler stops behind the Miner, on the side away from the rock. If a third ship is in the way, it stops on top of it. The two hulls may overlap, and this is not a contact.
- The hold of a Hauler has room for 4 units: ten containers of 0.4 each, which the map shows as they fill.
- One Hauler at a time for each Miner, which can go on digging meanwhile.
- `exchange` can also give energy to the Miner, as the agents do when the battery of a Miner is low. The Miner receives `energy * transfer_efficiency`. The same calls work for any ship at rest on an asteroid, for example one without the energy to leave.
- If the Miner leaves first, the Hauler gets a `partner_left` event. It can change its trip at once; otherwise it stops above the asteroid, with an `arrival` event.

## Docking

A ship sent to a station stops in its waiting area, which has 48 places in three rings. From there it asks for one of the terminals:

```python
engine.queue(station)           # waiting ships that can be called now
engine.dock(ship, terminal=0)   # None if the terminal or the way there is taken
engine.go_to(ship, asteroid, pace=0.4)  # a docked ship leaves through its own lane
```

The engine does not decide who goes first: it only grants a free place to the first ship that asks. Lanes are reserved, and the station powers the ships on them, so a ship out of energy never blocks the others.

The places of each level are in `docking.LEVELS`, in the same scale as the drawings. `engine.upgrade(station)` goes to the next one, when nobody is at a terminal or in a bay (event `upgraded`). A ship that is not in front of one of the four free lanes reaches the nearest one along the inner circle.

One more station can open during the simulation. Its place is kept from the moment it is added, and only a founder goes there:

```python
site = engine.add_site("MegaStation-2", engine.find_place())  # find_place gives None if there is no room
engine.go_to(founder, site, pace=0.4)
engine.open_site(founder)  # once it has arrived: the ship is gone (event `founded`), the station is there
```

## Derelicts

When the energy left is only just enough, a ship brakes into a circular orbit and becomes a derelict (events `braking`, `derelict`). A Hauler can reach it and trade energy for cargo:

```python
trip = engine.estimate_meeting(hauler, derelict, pace=0.4)
engine.meet(hauler, derelict, pace=0.4)              # raises a `meeting` event on arrival
engine.exchange(hauler, derelict, energy=2, cargo=1)  # a negative cargo goes from the hauler to the derelict
```

The derelict receives `energy * transfer_efficiency`. This parameter, in `ships`, together with `behaviour.hauler.ship_value`, makes recovery more or less worthwhile.

## Dyson ring

The ring has a fixed number of slots (`ring` in the scenario) that turn around the star as free orbits. A collector is built in the bay of a station, flies to a slot and stays there for good.

```python
ship = engine.build(station, "collector")  # None if the bay is not empty
engine.ring.free()                         # slots that nobody holds
trip = engine.estimate_slot(ship, slot=12, pace=0.6)
engine.go_to_slot(ship, slot=12, pace=0.6)
engine.power(), engine.harvested           # energy per tick, energy gathered so far
```

- A slot belongs to the first collector that leaves for it, so two never end up in the same place. If that collector becomes a derelict or changes slot, the first one is free again.
- The trip ends with a guided descent from outside the ring. So close to the star the panels power it, so it costs no energy.
- Once in place (event `installed`) the panels open in `opening_ticks`. A fully open collector (event `opened`) gathers `collector_power` per tick if both slots beside its own are taken, 85% of it with one neighbour and 70% (`isolated_yield`) alone.
- The engine counts the energy gathered and leaves its use to the agents.

## Drawings on the map

`web/src/sprites.ts` turns the SVG files of `web/src/art/` into textures. Each one starts 512 pixels wide and is redrawn at 1024 or 2048 when it grows on screen. From afar, and while a drawing loads, the map shows simple icons.

- Drawings keep the proportions of the engine: a Hauler fits the terminal where it docks.
- Planets and asteroids are lit from the side of the star.
- Planets take the drawing with their name, and so do the Moon, Io, Europa, Ganymede and Callisto. Any other moon looks like the Moon, and any other planet keeps its icon.
- A miner puts out its legs to land on an asteroid and its drill once it is there, and a collector opens its wings in its slot. What else moves, such as engine flames, is listed in `web/src/motion.ts`.
- The place reserved for a new station has no drawing, only an icon.
- From afar the Dyson ring is a line, bright where the collectors are.

## Sounds

Browsers allow sound only after a click or a key, so a page opened on a simulation under way is silent until then.

- **Music**: one piece in six layers that play in step. At first there is only the calm one. The others come in while the ring fills, and the last ones once it is almost complete.
- **Effects**: what happens in the view is heard, louder from nearby and from its own side. From afar only the main news are left, such as a crash or a new station, and faint messages.
- **Crowds**: engines, drills and yards have one voice for each kind, louder with more of them. The same effect waits a little before it plays again, and longer above 5×.
- **Silence**: ships and stations are silent in pause, and the music gets softer. Everything stops in a hidden tab.

`web/src/sounds.ts` lists the sounds, `web/src/soundscape.ts` decides what is heard, `web/src/player.ts` plays it.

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

The server sends codes, never sentences: every text lives in `web/src/i18n/`. Copy `en.ts` to a new file, translate it, and add it to `locales` in `index.ts`. TypeScript reports missing keys, and the language menu appears once there are two languages, on the setup page and under the gear.

## Tests

```sh
pytest
npm --prefix web test
```

After changing a scenario or the orbits, regenerate the reference used by the client tests with `python -m tests.generate_web_orbits`.

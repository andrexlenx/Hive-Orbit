# Drawings

The 28 Orbit illustrations, cut into named parts so that each part can be animated on its own. The SVG files are in `web/src/art/`; the scripts that draw them are here. Change a script, not an SVG.

```sh
pip install -e ".[art]"
python art/make_all.py        # or one of them: python art/make_hauler.py
```

At rest, every drawing looks the same as the original, pixel for pixel. There are two exceptions: the legs of the `Miner` come out from under the hull, not from on top of it, and the ships have attitude thrusters. The `Founder` and the levels 2 and 3 of the station, `MegaStation2` and `MegaStation3`, are new: they have no original. So are the four large moons of Jupiter: `Io`, `Europa`, `Ganymede` and `Callisto`.

`orbit_modules.py` holds the modules that the three levels share, `orbit_moons.py` what the moons of Jupiter share: craters, rays and long lines on the sphere. Their main features are where they are on the real moons, in a simpler shape.

`make_outlines.py` measures the outline of the three asteroids of the map and writes it for the engine, so that ships land where the rock is drawn. `make_all.py` runs it at the end; after `make_asteroid.py` alone, run it yourself.

## Rules every drawing follows

- A part is a group with a unique `data-part` name. A part can contain other parts.
- A part has no `transform` or `opacity` of its own, so an animation can set both freely.
- A part that turns or stretches has its pivot in its style, as `transform-origin`, in canvas units.
- A part that folds away has the transform that does it in `data-stowed`: one `translateX(..px)`, `translateY(..px)` or `rotate(..deg)`. The `Miner` uses it for the drill and the legs, which the hull hides when stowed, `DysonSegment` for its wings, and the `Founder` for its arms, its solar panels, its engines and its bow.
- The jets of the attitude thrusters are off at rest, so their group has `display="none"`. Remove it to show them. The flames of the `Founder` are hidden in the same way, because it is drawn open.
- `data-stage` in the `MegaStation` says when a piece is built: 1 core, 2 docks, 3 foundry, 4 shipyard, 5 services. Without the stages above a number, it is a station under construction.
- The levels of the `MegaStation` have the same scale: 380 units are one unit of the engine. If a terminal or a bay moves, change `LEVELS` in `hive_orbit/physics/places/docking.py` too.
- `background` (space, stars, distant asteroids) comes first. Remove it for a transparent drawing.
- Everything visible at the top level is a part. Drawn one by one in order, the top-level parts rebuild the picture, so each can become a texture.
- Ids start with the name of the drawing, so several drawings can share a page.

`tests/test_art.py` checks these rules.

## Animating a part

With the SVG inline in the page, CSS is enough. The pivot is already set:

```css
[data-part="reactor-ring"] { animation: turn 9s linear infinite; }
@keyframes turn { to { transform: rotate(360deg); } }
```

On the map, `web/src/sprites.ts` gives each moving part its own texture. A miner puts out its legs to land on an asteroid, then its drill, and takes them back when it leaves. A collector opens its wings once it is in its slot. The containers of a hauler appear as its hold fills. A founder that has reached its place turns, opens its arms and its panels, and then the station grows around its core, one stage after the other: `web/src/opening.ts` says when. A station that changes level fades into the next drawing.

These follow the engine. The rest is only for the eyes and runs in the browser: `web/src/motion.ts` lists, for each drawing, the parts that move and how. A new animation is a line there. It starts when the drawing is large enough to see it; the flames of the engines are always there, longer as the ship moves faster along its axis, and the attitude thrusters show what the main engines cannot do: turns, pushes to the side and backwards. "Animations", under the gear, turns all of it off.

## Parts

| Drawing | Parts to animate |
| --- | --- |
| Ships | `exhaust-*` (stretch with thrust), `nozzle-glow-*`, `reactor-ring`, `reactor-glow`, `light-*` |
| Ships, attitude thrusters | `jet-bow-port`, `jet-bow-starboard`, `jet-stern-*`, `jet-retro-*`: hidden, inside `jets`. `thruster-*` are the blocks they come out of |
| `Hauler` | `cargo-1` to `cargo-10` (hide for an empty hold), `sensor-port`, `sensor-starboard`, `cockpit` |
| `Miner` | `drill-flutes` (slide by 30 along x to spin the drill), `drill` (all of it; holds `drill-boom`, `drill-motor` and `drill-head`), `drill-sparks`, `drill-heat`, `leg-*` and `leg-*-shin`. Remove `asteroid` and `effects` for the ship alone |
| `Founder` | `arm-*` and `solar-*-1` to `solar-*-3` (fold them for the ship in flight), `engines` and `bow` (they slide under the core of the station), `core-ring`, `core-glow`, `docking-lights-*`, `docking-port-glow-*` |
| Dyson segments | `wing-up`, `wing-down`, `radiator-*`, `*-glints`. Turn the wings of `DysonSegment` by 92.8 and -92.8 degrees to fold them. Remove `sun` for the segment alone |
| Stations | `docking-lights-*`, `docking-port-glow-*`, `solar-array-*-panel-*`, `light-*` |
| `Station`, `MegaStation` | `furnace-ring`, `furnace-glow` |
| `Shipyard`, `MegaStation` | `robot-N-arm`, `robot-N-forearm`, `robot-N-torch`, `crane-*`, `bay-lights-*`, `departure-lane`, `core-ring`, `core-glow`, `radiator-*-glow`, `rack-*container-*` |
| `MegaStation` | `crucible-*`, `ingot-*`, `battery-*-charge`, `comms-dish`, `fabricator-*-glow`, `corridor-lights-*`, `node-lights-*`, `crew-windows-*` |
| `MegaStation2`, `MegaStation3` | the same as the `MegaStation`, with the place at the end of the name: `robot-1-arm-left`, `furnace-ring-right`. `MegaStation3` also has `habitat-ring` |
| Planets and moons | `lighting` (turn it to face the star; at rest the light comes from the upper left), `clouds`, `surface`, `glow` |
| `Io` | `lava` (it shines on the night side too), `plume-north` and `plume-south` (behind the edge of the disk) |
| `Sun` | `corona`, `granulation`, `fine-granulation`, `prominence`, `sunspots`, `glow` |
| Asteroids | `asteroid` (turn it to tumble; its shading turns with it) |

Ships head right, so `port` is the upper side and `starboard` the lower one. Dyson segments head left, towards the star: there `port` is the lower side.

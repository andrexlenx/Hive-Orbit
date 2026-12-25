import assert from "node:assert/strict";
import { readdirSync } from "node:fs";
import { test } from "node:test";
import { NO_JETS } from "../src/motion.ts";
import { SHIP_STATUS, type Body, type Init, type ShipRow, type ShipState, type Snapshot, type WorldEvent } from "../src/protocol.ts";
import { LAYERS, LOOPS, SHOTS, growth, layerGain, type Loop } from "../src/sounds.ts";
import { Soundscape, heard, type Engine, type View } from "../src/soundscape.ts";
import { World } from "../src/world.ts";

const body = (name: string, kind: Body["kind"], radius = 1): Body => ({
  name, kind, radius, keepOutRadius: 1, level: null, parent: -1, color: null, spectralClass: null, shapeSeed: null, tilt: 0, mirror: 1, orbit: null,
});
const init = () => ({
  setup: { worldScale: 1 }, bodies: [body("Star", "star", 10), body("A-1", "asteroid"), body("MegaStation", "station", 3)],
  ships: [{ id: 0, hull: "miner", radius: 0.6 }, { id: 1, hull: "hauler", radius: 0.6 }],
}) as unknown as Init;
const ship = (id: number, status: number, state: ShipState, parkedAt = -1): ShipRow => [id, 0, 0, 0, 0, 0, status, 1, 0, parkedAt, state === "digging" ? 1 : 0, -1, state];
const snapshot = (tick: number, ships: ShipRow[], paused = false, speed = 1): Snapshot => ({
  type: "snapshot", tick, paused, speed, ships, harvested: 0, power: 0, stations: [],
});
const near: View = { center: { x: 0, y: 0 }, zoom: 100, width: 1000, height: 800 }, far: View = { ...near, zoom: 1 };

/** A world whose sounds are written down instead of played. */
function listen() {
  const world = new World(init()), played: [string, number][] = [], loops = new Map<Loop, number>();
  const sound = new Soundscape(world, {
    play: (name, gain) => played.push([name, gain]), loop: (name, gain) => loops.set(name, gain), music: () => {},
  });
  let now = 0;
  const engines = new Map<number, Engine>([[0, { power: 0, jets: NO_JETS }], [1, { power: 1, jets: NO_JETS }]]);
  return {
    world, sound, played, loops, engines, names: () => played.map(([name]) => name),
    show(s: Snapshot, view = near) {
      now += 1000;
      world.receive(s, now);
      sound.snapshot(s);
      sound.frame(world.frame(now + 300)!, view, engines, now); // the whole way to this snapshot
    },
    event: (kind: string, id: number, data = {}, at = now) => sound.event({ type: "event", tick: 1, ship: id, kind, data } as unknown as WorldEvent, at),
  };
}

test("every sound has its file, and every file its sound", () => {
  const files = readdirSync(new URL("../src/sound", import.meta.url)).map((f) => f.replace(".mp3", ""));
  assert.deepEqual(files.sort(), [...SHOTS, ...Object.keys(LOOPS), ...LAYERS.map((l) => l.name)].sort());
});

test("the music gains layers while the swarm grows, and they stay in step", () => {
  const audible = (g: number) => LAYERS.filter((l) => layerGain(l, g) > 0.05).length;
  assert.equal(audible(growth(0, 120)), 1);
  assert.equal(audible(growth(120, 120)), LAYERS.length);
  const counts = Array.from({ length: 121 }, (_, n) => audible(growth(n, 120)));
  assert.deepEqual(counts, counts.toSorted((a, b) => a - b));
  assert.equal(growth(0, 0), 0); // a world without a ring
  for (const l of LAYERS) assert.ok(Math.abs(204.8 / l.seconds - Math.round(204.8 / l.seconds)) < 1e-9);
});

test("things are heard when they are near, from their side", () => {
  const size = [5, 70] as const;
  assert.equal(heard({ x: 0, y: 0 }, 3, size, 1, near).gain, 0);
  assert.equal(heard({ x: 0, y: 0 }, 100, size, 50, near).gain, 1);
  assert.ok(heard({ x: 4, y: 0 }, 100, size, 50, near).side > 0.5);
  assert.ok(heard({ x: -4, y: 0 }, 100, size, 50, near).side < -0.5);
  assert.equal(heard({ x: 20, y: 0 }, 100, size, 50, near).gain, 0); // out of the view
  assert.equal(heard({ x: 20, y: 0 }, 6000, size, 3000, near).gain, 1); // so large that it still fills it
});

test("ships are heard when they leave an asteroid or a station", () => {
  const s = listen();
  s.show(snapshot(1, [ship(0, SHIP_STATUS.parked, "full", 1), ship(1, SHIP_STATUS.docked, "docked", 2)]));
  assert.deepEqual(s.names(), []);
  s.show(snapshot(2, [ship(0, SHIP_STATUS.inFlight, "homeward"), ship(1, SHIP_STATUS.inFlight, "patrolling")]));
  assert.deepEqual(s.names().sort(), ["takeoff", "undocking"]);
});

test("the landing starts a little before the ground, once", () => {
  const s = listen(), row = ship(0, SHIP_STATUS.inFlight, "to-site");
  s.world.setRoute({ type: "route", ship: 0, target: 1, partner: -1, ringSlot: -1, arrival: 100, points: [] });
  for (const tick of [50, 85, 95, 99]) {
    s.show(snapshot(tick, [row]));
    assert.equal(s.played.length, tick < 90 ? 0 : 1);
  }
  assert.deepEqual(s.names(), ["landing"]);
});

test("the same sound is not repeated at once, and even less at high speed", () => {
  const s = listen();
  s.show(snapshot(1, [ship(0, SHIP_STATUS.inFlight, "exploring")]));
  for (const at of [0, 500, 1000]) s.event("contact", 0, {}, 10_000 + at);
  assert.equal(s.played.length, 2);
  s.show(snapshot(2, [ship(0, SHIP_STATUS.inFlight, "exploring")], false, 50));
  for (const at of [0, 500, 1000]) s.event("contact", 0, {}, 20_000 + at);
  assert.equal(s.played.length, 3);
});

test("from afar only what matters is left", () => {
  const s = listen();
  s.show(snapshot(1, [ship(0, SHIP_STATUS.inFlight, "exploring")]), far);
  s.event("docking", 0);
  assert.deepEqual(s.names(), []);
  s.event("impact", 0, { body: "A-1" });
  assert.ok(s.played[0]![1] > 0.3 && s.played[0]![1] < 0.6);
  s.sound.hide(); // another page covers the map
  s.event("upgraded", -1, { body: "MegaStation", level: 2 });
  assert.equal(s.names().at(-1), "upgraded");
});

test("engines and drills sound while they work, and are silent in pause", () => {
  const s = listen(), ships = [ship(0, SHIP_STATUS.parked, "digging", 1), ship(1, SHIP_STATUS.inFlight, "patrolling")];
  s.show(snapshot(1, ships));
  s.show(snapshot(2, ships));
  assert.ok(s.loops.get("drill")! > 0.5 && s.loops.get("engine-hauler")! > 0.5);
  assert.equal(s.loops.get("engine-miner"), 0);
  s.show(snapshot(2, ships, true));
  assert.ok([...s.loops.values()].every((gain) => gain === 0));
});

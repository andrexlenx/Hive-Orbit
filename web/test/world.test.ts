import assert from "node:assert/strict";
import { test } from "node:test";
import { OPENING } from "../src/opening.ts";
import { SHIP_STATUS, type Body, type Init, type ShipRow, type Snapshot } from "../src/protocol.ts";
import { World } from "../src/world.ts";

const body = (name: string, kind: Body["kind"]): Body => ({
  name, kind, radius: 1, keepOutRadius: 1, level: null, parent: -1, color: null, spectralClass: null, shapeSeed: null, tilt: 0, mirror: 1, orbit: null,
});
const init = (): Init => ({
  bodies: [body("Star", "star"), body("MegaStation", "station")], ships: [{ id: 0, hull: "founder", radius: 0.65 }],
}) as unknown as Init;
const snapshot = (tick: number, status: number, heading = 0, opening = 0): Snapshot =>
  ({ tick, ships: [[0, 0, 0, 0, 0, heading, status, 1, 0, 2, opening, -1, "opening"] as ShipRow], stations: [], harvested: 0, power: 0 }) as unknown as Snapshot;

test("a site appears and then becomes a station", () => {
  const world = new World(init()), before = world.init;
  world.setBody({ type: "body", id: 2, body: body("MegaStation-2", "site") });
  assert.notEqual(world.init, before); // the panels redraw
  assert.equal(before.bodies.length, 2);
  assert.equal(World.whoIs("MegaStation-2", world.init)?.type, "ship"); // nobody speaks from there yet
  world.setBody({ type: "body", id: 2, body: body("MegaStation-2", "station") });
  assert.deepEqual(World.whoIs("MegaStation-2", world.init), { type: "body", id: 2 });
});

test("a founder that has become a station is no longer a ship", () => {
  const world = new World(init());
  world.receive(snapshot(1, SHIP_STATUS.parked), 0);
  assert.equal(world.frame(0)!.ships.length, 1);
  world.receive(snapshot(2, SHIP_STATUS.founded), 100);
  assert.equal(world.frame(200)!.ships.length, 0);
  world.handle({ type: "event", tick: 2, ship: 0, kind: "founded", data: { body: "MegaStation" } });
  assert.deepEqual(world.current({ type: "ship", id: 0 }), { type: "body", id: 1 });
});

test("a founder that opens turns the way that stations face", () => {
  const world = new World(init()), heading = (at: number, opening: number) => {
    world.receive(snapshot(at, SHIP_STATUS.parked, 5, opening), at);
    return world.frame(at)!.ships[0]!.heading;
  };
  const start = heading(1, 0), later = heading(2, OPENING.turn[1] / 2);
  assert.ok(Math.abs(Math.sin(start - 5)) < 1e-9 && Math.abs(start) <= Math.PI);
  world.receive(snapshot(3, SHIP_STATUS.parked, 5, OPENING.turn[1]), 3);
  assert.ok(Math.abs(later) <= Math.abs(start));
  assert.ok(Math.abs(world.frame(1000)!.ships[0]!.heading) < 1e-9);
});

test("a station grows one stage after the other, and is whole before its opening ends", () => {
  const { stages, strip, stow } = OPENING;
  stages.forEach(([from, to], k) => assert.ok(from < to && from >= (stages[k - 1]?.[1] ?? 0)));
  assert.ok(stages.at(-1)![1] < 1);
  assert.ok(stow[1] <= stages[1][0] && strip[1] <= stages[1][0]); // the ship is folded when the docks cover it
});

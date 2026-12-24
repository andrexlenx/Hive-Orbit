import assert from "node:assert/strict";
import { test } from "node:test";
import { SHIP_STATUS, type Body, type Init, type ShipRow, type Snapshot } from "../src/protocol.ts";
import { World } from "../src/world.ts";

const body = (name: string, kind: Body["kind"]): Body => ({
  name, kind, radius: 1, keepOutRadius: 1, parent: -1, color: null, spectralClass: null, shapeSeed: null, tilt: 0, mirror: 1, orbit: null,
});
const init = (): Init => ({
  bodies: [body("Star", "star"), body("MegaStation", "station")], ships: [{ id: 0, hull: "founder", radius: 0.65 }],
}) as unknown as Init;
const snapshot = (tick: number, status: number): Snapshot =>
  ({ tick, ships: [[0, 0, 0, 0, 0, 0, status, 1, 0, 2, 0, -1, "opening"] as ShipRow], stations: [], harvested: 0, power: 0 }) as unknown as Snapshot;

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

import assert from "node:assert/strict";
import { test } from "node:test";
import type { Setup, WorldInfo } from "../src/protocol.ts";
import { fileName, fit, limits, mostSlots, readSetup, sameSetup, writeSetup } from "../src/setup.ts";

const setup: Setup = {
  name: "Base", world: "base", seed: 1, worldScale: 8, stations: 2, ships: { miner: 10, hauler: 14 },
  stock: { metal: 6, silicate: 10, energy: 150 }, slots: 120, settings: {},
};
const world: WorldInfo = {
  defaults: setup, minWorldScale: 1, maxStations: 4, shipsPerStation: 40, ringRadius: 16, slotPitch: (2 * Math.PI * 16) / 120, minSlots: 12,
  bodies: [], belts: [],
};

test("the ring has room for as many slots as stand side by side", () => {
  assert.equal(mostSlots(world, 1), 120);
  assert.equal(mostSlots(world, 8), 960);
});

test("a setup that the world allows stays as it is", () => {
  assert.deepEqual(fit(world, setup), setup);
});

test("a smaller world has fewer slots, and fewer stations have fewer ships", () => {
  assert.equal(fit(world, { ...setup, slots: 900, worldScale: 4 }).slots, 480);
  assert.deepEqual(fit(world, { ...setup, stations: 1, ships: { miner: 20, hauler: 60 } }).ships, { miner: 10, hauler: 30 });
  assert.equal(limits(world, setup).miner.max, 80 - 14);
});

test("a file gives back the setup that was written", () => {
  assert.deepEqual(readSetup(writeSetup(setup), [world]), setup);
  assert.ok(sameSetup(setup, readSetup(writeSetup(setup), [world])!));
  assert.ok(!sameSetup(setup, { ...setup, ships: { miner: 11, hauler: 14 } }));
});

test("the other parameters stay with the scenario, even if the page does not show them", () => {
  const changed = { ...setup, settings: { "asteroids.count": 200, "behaviour.trips.paces": [0.5, 0.4, 0.3, 0.2] } };
  assert.deepEqual(readSetup(writeSetup(changed), [world]), changed);
  assert.deepEqual(fit(world, changed).settings, changed.settings);
  assert.ok(sameSetup(changed, structuredClone(changed)) && !sameSetup(changed, setup) && !sameSetup(setup, changed));
  const { settings: _, ...old } = setup;
  assert.deepEqual(readSetup(JSON.stringify(old), [world]), setup);
});

test("other files are refused, and values out of range are brought back", () => {
  for (const text of ["", "[]", "null", '{"world":"base"}', JSON.stringify({ ...setup, world: "x" }), JSON.stringify({ ...setup, slots: "120" }),
    JSON.stringify({ ...setup, stock: null })]) assert.equal(readSetup(text, [world]), null, text);
  assert.equal(readSetup(JSON.stringify({ ...setup, stations: 9, slots: 5 }), [world])?.stations, 4);
});

test("the name of a file comes from the one of the scenario", () => {
  assert.equal(fileName("  Più stazioni, 3! "), "più-stazioni-3.json");
  assert.equal(fileName("../.."), "scenario.json");
});

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { CATALOG, pathsOf } from "../src/catalog.ts";
import { locales } from "../src/i18n/index.ts";
import { beltMaterial, changeSettings, isShare, numberOf, parameter, rangeOf, settingOf, tabOf } from "../src/parameters.ts";
import type { Setup, WorldInfo } from "../src/protocol.ts";
import { changesOf, fileName, fit, limits, mostSlots, readSetup, sameSetup, writeSetup } from "../src/setup.ts";

const setup: Setup = {
  name: "Base", world: "base", seed: 1, worldScale: 8, stations: 2, ships: { miner: 10, hauler: 14 },
  stock: { metal: 6, silicate: 10, energy: 150 }, slots: 120, settings: {},
};
// written by tests/generate_web_orbits.py
const worlds = JSON.parse(readFileSync(new URL("./worlds.json", import.meta.url), "utf8")) as WorldInfo[];
const world = worlds.find((w) => w.defaults.world === "base")!, planetary = worlds.find((w) => w.defaults.world === "planetary")!;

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

test("the other parameters stay with the scenario", () => {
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

test("every parameter has one place on the page, and a name in every language", () => {
  const listed = CATALOG.flatMap((c) => c.sections.flatMap(pathsOf));
  assert.deepEqual(listed.toSorted(), world.parameters.map((p) => p.path).filter((p) => tabOf(p) === "advanced").toSorted());
  for (const { parameters: names } of Object.values(locales)) {
    for (const { id, group, sections } of CATALOG) {
      assert.ok(names.categories[id] && names.groups[group], id);
      for (const s of sections) {
        assert.ok(names.sections[s.id], s.id);
        for (const x of "paths" in s ? s.paths : []) assert.ok(names.names[x], x);
        for (const x of "paths" in s ? [] : s.columns) assert.ok(names.columns[x], x);
        for (const x of "paths" in s ? [] : Object.keys(s.rows)) assert.ok(names.rows[x], x);
      }
    }
    for (const p of world.parameters) assert.ok(p.kind === "switch" || !p.unit || names.units[p.unit], p.path);
  }
});

test("only what differs from the world is kept", () => {
  const more = changeSettings(world, {}, { "asteroids.count": 200, "mining.dig_rate": 0.01, "stations.yields": [1, 1.25, 1.5] });
  assert.deepEqual(more, { "asteroids.count": 200 });
  assert.deepEqual(changeSettings(world, more, { "asteroids.count": 90 }), {});
  assert.deepEqual(changeSettings(planetary, {}, { "asteroids.count": 200 }), {});
  assert.equal(settingOf(planetary, {}, "asteroids.count"), 200);
});

test("of two values that limit each other, the one left alone follows", () => {
  const first = "stations.first_level", last = "stations.last_level";
  const low = changeSettings(world, {}, { [last]: 1 });
  assert.deepEqual(changeSettings(world, low, { [first]: 2 }), { [first]: 2, [last]: 2 });
  assert.deepEqual(changeSettings(world, {}, { "asteroids.largest": 0.5 }), { "asteroids.smallest": 0.5, "asteroids.largest": 0.5 });
  assert.equal(fit(world, { ...setup, stations: 3, settings: { "stations.most_stations": 2 } }).settings["stations.most_stations"], 3);
  assert.equal(rangeOf(world, setup, "stations.most_stations").min, 2);
});

test("some asteroids always have a class", () => {
  const settings = { "asteroids.c.share": 0, "asteroids.s.share": 0 };
  assert.equal(rangeOf(world, { ...setup, settings }, "asteroids.m.share").min, 0.01);
  assert.equal(rangeOf(world, { ...setup, settings }, "asteroids.c.share").min, 0);
});

test("the page counts the changes of each tab", () => {
  assert.deepEqual(Object.values(changesOf(world, world.defaults)).flat(), []);
  const changes = changesOf(world, { ...world.defaults, name: "Mine", seed: 7, stations: 2, settings: { "stations.founding": false, "asteroids.count": 9, "ring.shared": false, "stations.shared_stock": true } });
  assert.deepEqual(changes, { general: ["seed", "stations.shared_stock"], stations: ["stations", "stations.founding"], asteroids: ["asteroids.count"], advanced: ["ring.shared"] });
});

test("a file with parameters that the server would refuse is not read", () => {
  const read = (settings: object) => readSetup(JSON.stringify({ ...setup, settings }), [world]);
  for (const bad of [{ "asteroids.count": 0 }, { "asteroids.count": 1.5 }, { "asteroids.count": "9" }, { "ring.shared": 1 }, { "stations.yields": [1, 2] }, { "ring.size": 3 }]) {
    assert.equal(read(bad), null, JSON.stringify(bad));
  }
  assert.deepEqual(read({ "asteroids.count": 9, "asteroids.rarity": 3 })?.settings, { "asteroids.count": 9 });
});

test("shares are written as percentages, grades and rates are not", () => {
  const shares = ["ships.transfer_efficiency", "stations.yields", "behaviour.trips.paces", "asteroids.c.share", "behaviour.station.founding_load"];
  for (const p of shares) assert.ok(isShare(parameter(world, p)), p);
  for (const p of ["mining.dig_rate", "asteroids.c.richest", "stations.first_level", "ring.collector_power", "ring.shared"]) assert.ok(!isShare(parameter(world, p)), p);
});

test("the material of a belt grows with its asteroids", () => {
  // the mean of six belts drawn by the simulator is 867 and 1104
  const { metal, silicate } = beltMaterial(world, {}), twice = beltMaterial(world, { "asteroids.count": 2 * numberOf(world, {}, "asteroids.count") });
  assert.ok(Math.abs(metal - 863) < 1 && Math.abs(silicate - 1099) < 1 && Math.abs(twice.metal - 2 * metal) < 1e-6);
  const same = beltMaterial(world, { "asteroids.smallest": 1, "asteroids.largest": 1 });
  assert.ok(Math.abs(same.metal + same.silicate - 90 * 18) < 1e-6);
});

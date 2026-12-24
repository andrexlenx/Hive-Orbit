import assert from "node:assert/strict";
import { test } from "node:test";
import type { RingState, StatRow } from "../src/protocol.ts";
import { ringSlots, slotAt } from "../src/ring.ts";
import { axis, latest, marks, queues, thin } from "../src/stats.ts";

/** One station whose queue has `length` ships at every tick. */
const row = (tick: number, waited: number): StatRow => [tick, 0, 0, 0, 0, 0, 0, 0, 0, 0, [[waited, 0, 0, 0, 0, 0, 0]]];

test("the queue is a mean over the last 200 ticks", () => {
  const rows = [0, 0, 0, 0, 0, 100, 200, 300, 400].map((waited, k) => row(50 * k, waited)); // 2 ships from tick 200 on
  assert.deepEqual(queues(rows).map(([q]) => q), [0, 0, 0, 0, 0, 0.5, 1, 1.5, 2]);
});

test("a station that has just been founded has no queue before", () => {
  const rows = [row(0, 0), row(50, 0), row(100, 0)], young = row(100, 0)[10][0]!;
  rows[2]![10].push([50, ...young.slice(1)] as typeof young); // its first row: 50 already, in the last 100 ticks
  assert.deepEqual(queues(rows), [[0], [0], [0, 0.5]]);
});

test("the latest rows, and fewer of them", () => {
  const rows = Array.from({ length: 101 }, (_, k) => row(50 * k, 0));
  assert.equal(latest(rows, 0).length, 101);
  assert.deepEqual([latest(rows, 1000)[0]![0], latest(rows, 1000).at(-1)![0]], [4000, 5000]);
  const few = thin(rows, 14);
  assert.ok(few.length <= 14 && few.at(-1) === rows.at(-1));
});

test("axes start from zero and reach the highest value", () => {
  assert.deepEqual(axis(0.244, false), [0, 0.1, 0.2, 0.30000000000000004]);
  assert.deepEqual(axis(0, true), [0, 1]);
  for (const top of [1, 2, 3, 7, 34, 120, 961]) {
    const values = axis(top, true);
    assert.ok(values.at(-1)! >= top && values.every(Number.isInteger) && values.length <= 6, String(top));
  }
  assert.deepEqual(marks(24_000, 26_000, 5), [24_000, 24_500, 25_000, 25_500, 26_000]);
});

test("slots are lit, reserved or free, and an arc can go past the last one", () => {
  const ring: RingState = { type: "ring", slots: [[7, 4, 900], null, null, null, [9, 5, -1], null], arcs: [[4, 5, 3]] };
  assert.deepEqual(ringSlots(ring, [4, 5]).map((s) => [s.state, s.station]), [
    ["lit", 0], ["reserved", 0], ["free", -1], ["free", -1], ["reserved", 1], ["reserved", 0],
  ]);
});

test("the slot under the pointer: counter-clockwise from the right", () => {
  assert.deepEqual([slotAt(10, -1, 8), slotAt(1, -10, 8), slotAt(-10, 1, 8), slotAt(10, 1, 8)], [0, 1, 4, 7]);
});

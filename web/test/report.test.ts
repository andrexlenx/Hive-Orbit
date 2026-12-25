import assert from "node:assert/strict";
import { test } from "node:test";
import { atTick } from "../src/files.ts";
import type { Report } from "../src/protocol.ts";
import { csv, stationSeries, summaries } from "../src/report.ts";

const report = {
  measures: { tick: [0, 50, 100], energy: [4, 1, 7] },
  stations: { // the second one is founded at tick 100
    tick: [0, 50, 100, 100], station: ["A", "A", "A", "B"], waited: [0, 100, 150, 0], energy: [4, 1, 2, 5],
  },
} as unknown as Report;

test("each station has a value for each measure, also before it is there", () => {
  const [a, b] = stationSeries(report);
  assert.deepEqual([a!.name, a!.since, a!.columns["energy"]], ["A", 0, [4, 1, 2]]);
  assert.deepEqual([b!.name, b!.since, b!.columns["energy"]], ["B", 100, [0, 0, 5]]);
  assert.deepEqual(a!.queue, [0, 2, 1.5]);
});

test("a measure is summed up without the ticks", () => {
  assert.deepEqual(summaries(report), [{ name: "energy", first: 4, last: 7, least: 1, most: 7, mean: 4 }]);
});

test("tables become CSV", () => {
  assert.equal(csv({ tick: [0, 50], name: ['a "b", c', "d"] }), 'tick,name\r\n0,"a ""b"", c"\r\n50,d\r\n');
});

test("files say what they are and when they were saved", () => {
  assert.equal(atTick("Large swarm!", 12000, "hive"), "large-swarm-tick-12000.hive");
});

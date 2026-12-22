import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { anomalyTowards, bodyPositions, hermite, orbitPoint } from "../src/orbits.ts";
import type { Body } from "../src/protocol.ts";

interface Case { scenario: string; bodies: Body[]; times: { t: number; pos: [number, number][] }[] }
const cases = JSON.parse(readFileSync(new URL("./orbits.json", import.meta.url), "utf8")) as Case[];

for (const c of cases) {
  test(`client orbits match the engine: ${c.scenario}`, () => {
    for (const { t, pos } of c.times) {
      bodyPositions(c.bodies, t).forEach((p, i) => {
        const d = Math.hypot(p.x - pos[i]![0], p.y - pos[i]![1]);
        assert.ok(d < 1e-6, `${c.bodies[i]!.name} at tick ${t}: off by ${d}`);
      });
    }
  });
}

test("the Hermite curve passes through both ends with their velocities", () => {
  const f = (u: number) => hermite(1, 0.2, 5, -0.3, 20, u), h = 1e-6;
  assert.equal(f(0), 1);
  assert.equal(f(1), 5);
  assert.ok(Math.abs((f(h) - f(0)) / (h * 20) - 0.2) < 1e-4);
  assert.ok(Math.abs((f(1) - f(1 - h)) / (h * 20) + 0.3) < 1e-4);
});

test("the anomaly towards a point of the orbit gives that point back", () => {
  for (const n of [0.01, -0.01]) {
    const o = { a: 100, e: 0.3, omega: 0.7, m0: 0, n };
    for (const ecc of [-2.5, -0.4, 0, 1.2, 3]) {
      assert.ok(Math.abs(anomalyTowards(o, orbitPoint(o, ecc)) - ecc) < 1e-9);
    }
  }
});

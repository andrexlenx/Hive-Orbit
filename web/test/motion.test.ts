import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { MOTIONS, attitudeJets, enginePower } from "../src/motion.ts";
import { SHIP_STATUS, type Init } from "../src/protocol.ts";
import type { DrawnShip } from "../src/world.ts";

test("everything that moves is in the drawings", () => {
  for (const [file, motions] of Object.entries(MOTIONS)) {
    const svg = readFileSync(new URL(`../src/art/${file}.svg`, import.meta.url), "utf-8");
    const names = [...svg.matchAll(/data-part="([^"]+)"/g)].map((m) => m[1]!);
    for (const { parts, shifted } of motions) {
      for (const part of [...parts, ...shifted ? [shifted.part] : []]) {
        const wanted = new RegExp(`^${part.replace("*", ".+")}$`);
        assert.ok(names.some((n) => wanted.test(n)), `${file} has no ${part}`);
      }
    }
  }
});

test("what carries a part comes before it", () => {
  const folding = ["drill", "wing-up", "wing-down", "engines", "bow"]; // see SHIPS in src/sprites.ts
  for (const motions of Object.values(MOTIONS)) {
    motions.forEach((m, k) => {
      if (m.inside) assert.ok(folding.includes(m.inside) || motions.slice(0, k).some((o) => o.parts[0] === m.inside), m.inside);
    });
  }
});

// at 100 units from the star the orbital speed is 1
const init = {
  setup: { worldScale: 1 },
  bodies: [{ kind: "star", parent: -1, orbit: null }, { kind: "asteroid", parent: 0, orbit: { a: 100, n: 0.01 } }],
} as unknown as Init;
const ship = (d: Partial<DrawnShip>) => ({ x: 100, y: 0, vx: 0, vy: 1, ax: 0, ay: 0, spin: 0, heading: 0, status: SHIP_STATUS.inFlight, route: {}, ...d }) as DrawnShip;
const power = (d: Partial<DrawnShip>) => enginePower(ship(d), init);

test("the engines follow the speed along the axis of the ship", () => {
  assert.ok(power({}) < 1e-9); // as fast as everything else at that distance
  assert.ok(power({ vx: 0.2 }) > 0.4 && power({ vx: 0.2 }) < power({ vx: 0.5 }) && power({ vx: 0.5 }) < 1);
  assert.equal(power({ vx: -0.5 }).toFixed(6), power({ vx: 0.5 }).toFixed(6)); // it brakes, tail ahead
  assert.ok(power({ vx: 0.5, heading: Math.PI / 2 }) < 1e-9); // sideways
});

test("the engines are off when the ship is at rest or drifts", () => {
  assert.equal(power({ vx: 0.5, route: null }), 0);
  for (const status of [SHIP_STATUS.parked, SHIP_STATUS.docked, SHIP_STATUS.derelict, SHIP_STATUS.installed, SHIP_STATUS.lost]) {
    assert.equal(power({ vx: 0.5, status }), 0);
  }
  assert.ok(power({ vx: 0.5, status: SHIP_STATUS.braking, route: null }) > 0.5);
});

test("the attitude thrusters do what the main engines cannot", () => {
  const jets = (d: Partial<DrawnShip>, spin = 0) => attitudeJets(ship(d), spin, init);
  assert.deepEqual(jets({ ax: 0.01 }), { side: 0, turn: 0, back: 0 }); // forward
  assert.ok(jets({ ax: -0.01 }).back > 0.5);
  assert.ok(jets({ ay: 0.01 }).side > 0.5 && jets({ ay: -0.01 }).side < -0.5); // the nose is on the right, port is up
  assert.ok(Math.abs(jets({ ax: 0.01, heading: Math.PI / 2 }).side + jets({ ay: 0.01 }).side) < 1e-9);
  assert.ok(jets({ spin: 0.2 }).turn > 0.5); // it starts to turn
  assert.equal(jets({ spin: 0.2 }, 0.2).turn, 0); // it goes on by itself
  assert.ok(jets({}, 0.2).turn < -0.5); // it stops
  assert.deepEqual(jets({ ay: 0.01, status: SHIP_STATUS.docked }), { side: 0, turn: 0, back: 0 });
});

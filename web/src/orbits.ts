// Same formulas as hive_orbit/physics/space/orbits.py: test/orbits.test.ts compares the two.

import type { Body, Orbit } from "./protocol.ts";

export interface Point { x: number; y: number }

export function eccentricAnomaly(o: Orbit, t: number): number {
  const turn = 2 * Math.PI;
  let m = (o.m0 + Math.abs(o.n) * t) % turn;
  if (m > Math.PI) m -= turn;
  if (m < -Math.PI) m += turn;
  let ecc = m + o.e * Math.sin(m);
  for (let k = 0; k < 30; k++) {
    const step = (ecc - o.e * Math.sin(ecc) - m) / (1 - o.e * Math.cos(ecc));
    ecc -= step;
    if (Math.abs(step) < 1e-13) break;
  }
  return ecc;
}

/** Point of the orbit at a given eccentric anomaly: also used to draw it. */
export function orbitPoint(o: Orbit, ecc: number): Point {
  const direction = o.n < 0 ? -1 : 1;
  const x = o.a * (Math.cos(ecc) - o.e);
  const y = direction * o.a * Math.sqrt(1 - o.e * o.e) * Math.sin(ecc);
  const c = Math.cos(o.omega), s = Math.sin(o.omega);
  return { x: c * x - s * y, y: s * x + c * y };
}

/** Eccentric anomaly of the orbit point roughly in the direction of p, relative to the parent. */
export function anomalyTowards(o: Orbit, p: Point): number {
  const c = Math.cos(o.omega), s = Math.sin(o.omega), direction = o.n < 0 ? -1 : 1;
  const x = c * p.x + s * p.y, y = c * p.y - s * p.x;
  return Math.atan2(direction * y / Math.sqrt(1 - o.e * o.e), x + o.a * o.e);
}

/** Absolute positions of all bodies at tick t, which may be fractional. */
export function bodyPositions(bodies: readonly Body[], t: number): Point[] {
  const done: (Point | undefined)[] = new Array(bodies.length);
  const compute = (i: number): Point => {
    const known = done[i];
    if (known) return known;
    const body = bodies[i]!;
    let p: Point = { x: 0, y: 0 };
    if (body.orbit && body.parent >= 0) {
      const parent = compute(body.parent), r = orbitPoint(body.orbit, eccentricAnomaly(body.orbit, t));
      p = { x: parent.x + r.x, y: parent.y + r.y };
    }
    done[i] = p;
    return p;
  };
  return bodies.map((_, i) => compute(i));
}

/** Hermite curve between two states dt ticks apart; u goes from 0 to 1. */
export function hermite(p0: number, v0: number, p1: number, v1: number, dt: number, u: number): number {
  const u2 = u * u, u3 = u2 * u;
  return (2 * u3 - 3 * u2 + 1) * p0 + (u3 - 2 * u2 + u) * dt * v0
    + (3 * u2 - 2 * u3) * p1 + (u3 - u2) * dt * v1;
}

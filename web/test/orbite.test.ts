import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { hermite, posizioniCorpi } from "../src/orbite.ts";
import type { Corpo } from "../src/protocollo.ts";

interface Caso { scenario: string; corpi: Corpo[]; istanti: { t: number; pos: [number, number][] }[] }
const casi = JSON.parse(readFileSync(new URL("./orbite.json", import.meta.url), "utf8")) as Caso[];

for (const c of casi) {
  test(`le orbite del client coincidono con quelle dell'engine: ${c.scenario}`, () => {
    for (const { t, pos } of c.istanti) {
      posizioniCorpi(c.corpi, t).forEach((p, i) => {
        const d = Math.hypot(p.x - pos[i]![0], p.y - pos[i]![1]);
        assert.ok(d < 1e-6, `${c.corpi[i]!.nome} al tick ${t}: scarto ${d}`);
      });
    }
  });
}

test("la curva di Hermite passa per i due estremi con le loro velocità", () => {
  const f = (u: number) => hermite(1, 0.2, 5, -0.3, 20, u), h = 1e-6;
  assert.equal(f(0), 1);
  assert.equal(f(1), 5);
  assert.ok(Math.abs((f(h) - f(0)) / (h * 20) - 0.2) < 1e-4);
  assert.ok(Math.abs((f(1) - f(1 - h)) / (h * 20) + 0.3) < 1e-4);
});

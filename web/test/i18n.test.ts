import assert from "node:assert/strict";
import { test } from "node:test";
import { createI18n, locales } from "../src/i18n/index.ts";

test("an unknown language falls back to English", () => {
  for (const code of ["xx", "toString"]) assert.equal(createI18n(code).locale, "en");
});

test("names missing from a locale keep the scenario name", () => {
  const { bodyName, shipName } = createI18n("en");
  assert.equal(bodyName("AST-001"), "AST-001");
  assert.equal(shipName("hauler", 0), "Hauler 1");
  assert.equal(shipName("tug", 2), "tug 3");
});

test("a new language can translate names and reorder sentences", () => {
  locales.test = {
    ...locales.en!,
    bodyNames: { Earth: "Terra" },
    events: { ...locales.en!.events, impact: (tick, ship, body) => `${body} < ${ship} @ ${tick}` },
  };
  const { t, bodyName } = createI18n("test");
  assert.equal(t.events.impact("5", "Miner 1", bodyName("Earth")), "Terra < Miner 1 @ 5");
  delete locales.test;
});

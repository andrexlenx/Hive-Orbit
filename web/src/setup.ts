// The rules of the setup page: which values a world allows, and scenarios as files.

import { changeSettings, findParameter, isValid, numberOf, same, tabOf, type Range, type Tab } from "./parameters.ts";
import type { Setup, WorldInfo } from "./protocol.ts";

export const WORLD_SCALES = [1, 4, 8, 16, 32];
const MOST_STOCK = 1_000_000;
const LARGEST_SEED = 2 ** 32 - 1;
const LARGEST_SCALE = 100;
export const LONGEST_NAME = 80;

/** How many slots stand side by side in the ring. The same as `most_slots` in hive_orbit/physics/scenario.py. */
export function mostSlots(w: WorldInfo, worldScale: number): number {
  return Math.floor((2 * Math.PI * w.ringRadius * worldScale) / w.slotPitch + 1e-6);
}

export interface Limits { stations: Range; miner: Range; hauler: Range; stock: Range; slots: Range; seed: Range }

/** What each field can hold, given the others. */
export function limits(w: WorldInfo, s: Setup): Limits {
  const ships = w.shipsPerStation * s.stations;
  return {
    stations: { min: 1, max: w.maxStations },
    miner: { min: 0, max: ships - s.ships.hauler },
    hauler: { min: 0, max: ships - s.ships.miner },
    stock: { min: 0, max: MOST_STOCK },
    slots: { min: w.minSlots, max: mostSlots(w, s.worldScale) },
    seed: { min: 0, max: LARGEST_SEED },
  };
}

export const clamp = (x: number, { min, max }: Range): number => Math.min(max, Math.max(min, x));

/** The closest setup that the world allows: fewer stations have room for fewer ships, a smaller
 * ring for fewer slots. */
export function fit(w: WorldInfo, s: Setup): Setup {
  const whole = (x: number, range: Range) => clamp(Math.round(x), range);
  const worldScale = clamp(s.worldScale, { min: w.minWorldScale, max: LARGEST_SCALE });
  const { stations: ofStations, stock, seed } = limits(w, s), stations = whole(s.stations, ofStations);
  const room = w.shipsPerStation * stations;
  let miner = Math.max(0, Math.round(s.ships.miner)), hauler = Math.max(0, Math.round(s.ships.hauler));
  if (miner + hauler > room) {
    miner = Math.round((miner * room) / (miner + hauler));
    hauler = room - miner;
  }
  const most = "stations.most_stations"; // those at the start count too
  const settings = changeSettings(w, s.settings, numberOf(w, s.settings, most) < stations ? { [most]: stations } : {});
  return {
    name: s.name.slice(0, LONGEST_NAME), world: w.defaults.world, seed: whole(s.seed, seed), worldScale, stations, ships: { miner, hauler },
    stock: { metal: clamp(s.stock.metal, stock), silicate: clamp(s.stock.silicate, stock), energy: clamp(s.stock.energy, stock) },
    slots: whole(s.slots, { min: w.minSlots, max: mostSlots(w, worldScale) }), settings,
  };
}

/** Every value of a setup but its name and its world, by a path. */
const values = (s: Setup) => ({
  seed: s.seed, worldScale: s.worldScale, slots: s.slots, stations: s.stations, "ships.miner": s.ships.miner, "ships.hauler": s.ships.hauler,
  "stock.metal": s.stock.metal, "stock.silicate": s.stock.silicate, "stock.energy": s.stock.energy, ...s.settings,
}) as Record<string, Setup["settings"][string]>;

export function sameSetup(a: Setup, b: Setup): boolean {
  const x = values(a), y = values(b);
  return a.name === b.name && a.world === b.world && Object.keys({ ...x, ...y }).every((k) => same(x[k], y[k]));
}

/** What a setup changes in its world, by the tab where it is. */
export function changesOf(w: WorldInfo, s: Setup): Record<Tab, string[]> {
  const initial = values({ ...w.defaults, settings: {} }), changes: Record<Tab, string[]> = { general: [], stations: [], asteroids: [], advanced: [] };
  for (const [path, value] of Object.entries(values(s))) {
    if (path in s.settings) changes[tabOf(path)].push(path);
    else if (!same(value, initial[path])) changes[path === "stations" ? "stations" : "general"].push(path);
  }
  return changes;
}

/** The content of a file. Null if it is not a scenario, or if its world does not exist here. */
export function readSetup(text: string, worlds: readonly WorldInfo[]): Setup | null {
  let d: unknown;
  try { d = JSON.parse(text); } catch { return null; }
  const record = (x: unknown): Record<string, unknown> => (typeof x === "object" && x !== null ? x as Record<string, unknown> : {});
  const s = record(d), ships = record(s.ships), stock = record(s.stock);
  const settings = record(s.settings) as Setup["settings"]; // older files have none
  const w = worlds.find((x) => x.defaults.world === s.world);
  const numbers = [s.seed, s.worldScale, s.stations, s.slots, ships.miner, ships.hauler, stock.metal, stock.silicate, stock.energy];
  if (!w || typeof s.name !== "string" || !numbers.every(Number.isFinite)) return null;
  for (const [path, value] of Object.entries(settings)) {
    const p = findParameter(w, path);
    if (!p || !isValid(p, value)) return null;
  }
  return fit(w, { ...(d as Setup), settings });
}

export function writeSetup(s: Setup): string {
  return JSON.stringify(s, null, 2) + "\n";
}

export function fileName(name: string, extension = "json"): string {
  return `${name.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-+|-+$/g, "") || "scenario"}.${extension}`;
}

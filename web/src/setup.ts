// The rules of the setup page: which values a world allows, and scenarios as files.

import type { Setting, Setup, WorldInfo } from "./protocol.ts";

export const WORLD_SCALES = [1, 4, 8, 16, 32];
const MOST_STOCK = 1_000_000;
const LARGEST_SEED = 2 ** 32 - 1;
const LARGEST_SCALE = 100;
export const LONGEST_NAME = 80;

/** How many slots stand side by side in the ring. The same as `most_slots` in hive_orbit/physics/scenario.py. */
export function mostSlots(w: WorldInfo, worldScale: number): number {
  return Math.floor((2 * Math.PI * w.ringRadius * worldScale) / w.slotPitch + 1e-6);
}

export interface Range { min: number; max: number }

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
  return {
    name: s.name.slice(0, LONGEST_NAME), world: w.defaults.world, seed: whole(s.seed, seed), worldScale, stations, ships: { miner, hauler },
    stock: { metal: clamp(s.stock.metal, stock), silicate: clamp(s.stock.silicate, stock), energy: clamp(s.stock.energy, stock) },
    slots: whole(s.slots, { min: w.minSlots, max: mostSlots(w, worldScale) }), settings: s.settings,
  };
}

export function sameSetup(a: Setup, b: Setup): boolean {
  return a.name === b.name && a.world === b.world && a.seed === b.seed && a.worldScale === b.worldScale && a.stations === b.stations
    && a.slots === b.slots && a.ships.miner === b.ships.miner && a.ships.hauler === b.ships.hauler
    && a.stock.metal === b.stock.metal && a.stock.silicate === b.stock.silicate && a.stock.energy === b.stock.energy
    && sameSettings(a.settings, b.settings);
}

function sameSettings(a: Record<string, Setting>, b: Record<string, Setting>): boolean {
  const keys = Object.keys(a);
  return keys.length === Object.keys(b).length && keys.every((k) => k in b && String(a[k]) === String(b[k]));
}

/** The content of a file. Null if it is not a scenario, or if its world does not exist here. */
export function readSetup(text: string, worlds: readonly WorldInfo[]): Setup | null {
  let d: unknown;
  try { d = JSON.parse(text); } catch { return null; }
  const record = (x: unknown): Record<string, unknown> => (typeof x === "object" && x !== null ? x as Record<string, unknown> : {});
  const s = record(d), ships = record(s.ships), stock = record(s.stock);
  const settings = record(s.settings) as Record<string, Setting>; // the server checks them; older files have none
  const w = worlds.find((x) => x.defaults.world === s.world);
  const numbers = [s.seed, s.worldScale, s.stations, s.slots, ships.miner, ships.hauler, stock.metal, stock.silicate, stock.energy];
  if (!w || typeof s.name !== "string" || !numbers.every(Number.isFinite)) return null;
  return fit(w, { ...(d as Setup), settings });
}

export function writeSetup(s: Setup): string {
  return JSON.stringify(s, null, 2) + "\n";
}

export function fileName(name: string): string {
  return `${name.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-+|-+$/g, "") || "scenario"}.json`;
}

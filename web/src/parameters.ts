// The parameters that a scenario can change in its world: what each one can hold, and on which tab it is.

import type { Parameter, Setting, Setup, WorldInfo } from "./protocol.ts";

type Settings = Setup["settings"];

const byPath = new WeakMap<WorldInfo, Map<string, Parameter>>();

export function findParameter(w: WorldInfo, path: string): Parameter | undefined {
  let known = byPath.get(w);
  if (!known) byPath.set(w, known = new Map(w.parameters.map((p) => [p.path, p])));
  return known.get(path);
}

export function parameter(w: WorldInfo, path: string): Parameter {
  const p = findParameter(w, path);
  if (!p) throw new Error(`unknown parameter: ${path}`);
  return p;
}

/** Its value in a scenario. */
export function settingOf(w: WorldInfo, settings: Settings, path: string): Setting {
  return settings[path] ?? parameter(w, path).value;
}

export const numberOf = (w: WorldInfo, settings: Settings, path: string): number => settingOf(w, settings, path) as number;

export const same = (a: Setting | undefined, b: Setting | undefined): boolean => String(a) === String(b);

/** As the server: see `_checked` in hive_orbit/settings/fields.py. */
export function isValid(p: Parameter, value: unknown): value is Setting {
  if (p.kind === "switch") return typeof value === "boolean";
  const good = (x: unknown) => Number.isFinite(x) && (x as number) >= p.min && (x as number) <= p.max && (!p.whole || Number.isInteger(x));
  return p.kind === "number" ? good(value) : Array.isArray(value) && value.length === p.value.length && value.every(good);
}

const CLASSES = ["c", "s", "m"];
/** The first of each pair cannot be larger than the second: those of `ordered` in hive_orbit/settings. */
const PAIRS: [string, string][] = [
  ["asteroids.smallest", "asteroids.largest"], ...CLASSES.map((c): [string, string] => [`asteroids.${c}.poorest`, `asteroids.${c}.richest`]),
  ["stations.first_level", "stations.last_level"], ["behaviour.contracts.rescue_interval", "behaviour.contracts.longest_rescue_interval"],
];

/** The settings with other values, without those that are already so in the world. Of two that limit each
 * other, the one that has not just changed follows. */
export function changeSettings(w: WorldInfo, settings: Settings, changes: Settings): Settings {
  const next = { ...settings, ...changes };
  for (const [low, high] of PAIRS) {
    if (!findParameter(w, low) || numberOf(w, next, low) <= numberOf(w, next, high)) continue;
    if (high in changes && !(low in changes)) next[low] = next[high]!;
    else next[high] = settingOf(w, next, low);
  }
  return Object.fromEntries(Object.entries(next).filter(([path, value]) => !same(value, findParameter(w, path)?.value)));
}

export interface Range { min: number; max: number }

/** What a number can be, given the others. */
export function rangeOf(w: WorldInfo, { stations, settings }: Setup, path: string): Range {
  const p = parameter(w, path);
  if (p.kind === "switch") throw new Error(`not a number: ${path}`);
  let { min } = p;
  if (path === "stations.most_stations") min = stations;
  const share = /^asteroids\.(.)\.share$/.exec(path);
  if (share && CLASSES.every((c) => c === share[1] || numberOf(w, settings, `asteroids.${c}.share`) === 0)) min = 0.01; // some class must be left
  return { min, max: p.max };
}

const SHARES = /^(asteroids\..\.share|ships\.fault_rate|stations\.yields|behaviour\.station\.founding_load)$/;

/** Whether people read it better as a percentage. */
export const isShare = (p: Parameter): boolean => p.kind !== "switch" && !p.unit && !p.whole && (p.max === 1 || SHARES.test(p.path));

export type Tab = "general" | "stations" | "asteroids" | "advanced";
export const TABS: Tab[] = ["general", "stations", "asteroids", "advanced"];
export const SHARED_STOCK = "stations.shared_stock"; // next to the initial resources
const ON_STATIONS = ["stations.first_level", "stations.last_level", "stations.founding", "stations.most_stations"];

export const tabOf = (path: string): Tab => (path === SHARED_STOCK ? "general" : path.startsWith("asteroids.") ? "asteroids" : ON_STATIONS.includes(path) ? "stations" : "advanced");

/** The ore of a whole belt, on average: `Asteroids` in hive_orbit/settings and `_belt` in hive_orbit/physics/scenario.py. */
export function beltMaterial(w: WorldInfo, settings: Settings): { metal: number; silicate: number } {
  const of = (path: string) => numberOf(w, settings, `asteroids.${path}`);
  const smallest = of("smallest"), largest = of("largest"), shares = CLASSES.map((c) => of(`${c}.share`));
  // small ones are more frequent: this is the mean of the squared radius
  const squared = largest - smallest < 1e-6 ? smallest ** 2 : (2 * Math.log(largest / smallest)) / (smallest ** -2 - largest ** -2);
  const ore = of("count") * of("ore_per_area") * squared;
  const metal = CLASSES.reduce((sum, c, k) => sum + shares[k]! * of(`${c}.metal`), 0) / shares.reduce((a, b) => a + b, 0);
  return { metal: ore * metal, silicate: ore * (1 - metal) };
}

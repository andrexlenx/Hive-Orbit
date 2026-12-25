// Every sound of web/src/sound, and how the simulation uses it. The scripts in sound/ make the files.

/** Files that repeat hold a little more than one turn, before and after: MP3 needs it for a clean joint. */
export const MARGIN = 0.1;

/** Sounds that repeat as long as something lasts, with the length of a turn in seconds. */
export const LOOPS = {
  "engine-miner": 6, "engine-hauler": 6, "engine-collector": 6, drill: 4.16, welding: 12, station: 11.5, star: 12,
} as const;
export type Loop = keyof typeof LOOPS;

/** Sounds of the interface: always as loud as they are. */
export const INTERFACE = ["click", "on", "off", "select", "open", "close", "pause", "resume", "start", "exit", "offline"] as const;

/** Sounds of what happens in the world. `every`: seconds before the same one can be heard again.
 * `afar`: how much of it is left when it happens far from the view, or out of it. */
export const HAPPENINGS = {
  thruster: { every: 0.7, afar: 0 }, landing: { every: 1.5, afar: 0 }, takeoff: { every: 1.5, afar: 0 },
  docking: { every: 3, afar: 0 }, undocking: { every: 3, afar: 0 }, cargo: { every: 2.5, afar: 0 }, collector: { every: 3, afar: 0.12 },
  contact: { every: 0.8, afar: 0 }, warning: { every: 2, afar: 0.12 }, built: { every: 2, afar: 0.15 },
  energy: { every: 3, afar: 0.3 }, derelict: { every: 3, afar: 0.4 }, impact: { every: 0.8, afar: 0.45 },
  upgraded: { every: 3, afar: 0.6 }, founded: { every: 4, afar: 0.6 },
  "say-call": { every: 1, afar: 0.22 }, "say-propose": { every: 1, afar: 0.22 }, "say-accept": { every: 1, afar: 0.22 },
  "say-reject": { every: 1, afar: 0.22 }, "say-inform": { every: 2.5, afar: 0.22 }, "say-failure": { every: 1, afar: 0.22 },
} as const;
export type Happening = keyof typeof HAPPENINGS;
export type Shot = Happening | (typeof INTERFACE)[number];
export const SHOTS = [...INTERFACE, ...Object.keys(HAPPENINGS)] as Shot[];

/** The music is one piece in layers, which play in step. Each comes in while the swarm grows from the first
 * value to the second: see `growth`. `seconds` is the length of a turn, a divisor of the longest. */
export const LAYERS = [
  { name: "music-calm", seconds: 204.8, from: -1, to: 0 }, // always there
  { name: "music-flow", seconds: 204.8, from: 0.04, to: 0.26 },
  { name: "music-pulse", seconds: 51.2, from: 0.2, to: 0.4 },
  { name: "music-drive", seconds: 204.8, from: 0.38, to: 0.58 },
  { name: "music-beat", seconds: 51.2, from: 0.55, to: 0.75 },
  { name: "music-glory", seconds: 204.8, from: 0.74, to: 0.96 },
] as const;
export type Layer = (typeof LAYERS)[number];

/** From 0 to 1 while x goes from `from` to `to`, slowly at both ends. */
export function smooth(from: number, to: number, x: number): number {
  const u = Math.min(Math.max((x - from) / (to - from), 0), 1);
  return u * u * (3 - 2 * u);
}

/** How loud a layer is, from 0 to 1. The calm one makes some room for the others. */
export const layerGain = (l: Layer, growth: number): number =>
  l.name === "music-calm" ? 1 - 0.25 * smooth(0.5, 1, growth) : smooth(l.from, l.to, growth);

/** How far the swarm is, from 0 to 1 when every slot of the ring has its collector. A little ahead of the
 * share of the slots, because in a large ring the first hundred collectors already make a busy world. */
export const growth = (installed: number, slots: number): number => (slots > 0 ? Math.min(installed / slots, 1) ** 0.75 : 0);

/** What a volume from 0 to 100 does to the sound: the ear hears equal steps. */
export const loudness = (volume: number): number => 1.5 * (volume / 100) ** 2;

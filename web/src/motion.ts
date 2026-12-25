// What moves in the drawings, and how. All of this is only for the eyes: the engine knows nothing
// about it, and the map can do without. Names of the parts: see art/README.md.

import { SHIP_STATUS, type Body, type Init } from "./protocol.ts";
import type { DrawnShip } from "./world.ts";

/** What an animation depends on. */
export interface Cue {
  time: number; // ms, not the same for all, so that they do not blink together
  power: number; // of the main engines, from 0 to 1
  jets: Jets;
  digging: boolean;
}

/** What the attitude thrusters do, from -1 to 1: they push to port, turn to port, push backwards (from 0). */
export interface Jets { side: number; turn: number; back: number }
export const NO_JETS: Jets = { side: 0, turn: 0, back: 0 };

/** How to show a part. The resting drawing is { turn: 0, x: 0, stretch: 1, size: 1, alpha: 1 }. */
export interface Pose {
  turn?: number; // radians, around the pivot of the part
  x?: number; // canvas units, along its own horizontal axis
  stretch?: number; // along that axis
  size?: number;
  alpha?: number;
}

/** Some parts of a drawing that move as one. */
export interface Moving {
  parts: string[]; // * stands for any text
  lamps?: boolean; // take what is inside the parts, not the parts
  every?: [number, number]; // [k, n]: of all these, one every n, from the k-th
  shifted?: { part: string; x: number }; // draw a part inside it out of place
  inside?: string; // the moving or folding part that carries it, listed before
  below?: boolean; // under the rest of the drawing
  masked?: boolean; // slides on the face of a planet, and must not leave it
  engine?: boolean; // worth showing even when the drawing is small
  pose: (cue: Cue) => Pose;
}

const TURN = 2 * Math.PI;
/** From 1 down to `low` and back. */
const wave = (time: number, period: number, low: number) => low + (1 - low) * (0.5 + 0.5 * Math.cos((TURN * time) / period));
/** From -1 to 1 and back. */
const swing = (time: number, period: number) => Math.sin((TURN * time) / period);
/** Irregular, but always the same: between 0 and 1. */
const flicker = (time: number, period: number) => 0.5 + 0.3 * Math.sin((TURN * time) / period) + 0.2 * Math.sin((TURN * time) / (period * 0.37) + 1);

const pulse = (parts: string[], period: number, low: number, more: Partial<Moving> = {}): Moving =>
  ({ parts, ...more, pose: ({ time }) => ({ alpha: wave(time, period, low) }) });
const spin = (part: string, period: number, more: Partial<Moving> = {}): Moving =>
  ({ parts: [part], ...more, pose: ({ time }) => ({ turn: (TURN * time) / period }) });
/** Groups that light up one after the other. */
const chase = (parts: string[], groups: number, period: number, more: Partial<Moving> = {}): Moving[] =>
  Array.from({ length: groups }, (_, k) => pulse(parts, period, 0.15, {
    lamps: true, every: [k, groups], ...more,
    pose: ({ time }) => ({ alpha: wave(time - (k * period) / groups, period, 0.15) }),
  }));
/** Position lights: a flash, then dark. */
const lights = (parts: string[], groups: number, more: Partial<Moving> = {}): Moving[] =>
  Array.from({ length: groups }, (_, k) => ({
    parts, every: [k, groups], ...more, pose: ({ time }) => ({ alpha: (time / 1800 + k / groups) % 1 < 0.55 ? 1 : 0.1 }),
  }));
const drift = (parts: string[], x: number): Moving =>
  ({ parts, masked: true, pose: ({ time }) => ({ x: x * swing(time, 24_000) }) });

/** The flame is as long and as bright as the engine is strong, and never still. */
const flame = (part: string, k: number): Moving => ({
  parts: [part], below: true, engine: true, pose: ({ time, power }) => ({
    stretch: (0.25 + 1.35 * power) * (0.88 + 0.24 * flicker(time + 130 * k, 520)),
    size: 0.75 + 0.35 * power,
    alpha: Math.min(4 * power, 0.45 + 0.55 * power),
  }),
});
const engines = (...names: string[]): Moving[] => [
  ...names.map((n, k) => flame(`exhaust-${n}`, k)),
  { parts: ["nozzle-glow-*"], pose: ({ time, power }) => ({ alpha: power * (0.75 + 0.25 * flicker(time, 520)) }) },
];
/** The jets of a ship: each one pushes away from the side where it is. */
const jet = (name: string, level: (j: Jets) => number, more: Partial<Moving> = {}): Moving => ({
  parts: [`jet-${name}`], below: true, engine: true, ...more, pose: ({ time, jets }) => {
    const p = Math.min(level(jets), 1);
    return { size: (0.7 + 0.35 * p) * (0.94 + 0.12 * flicker(time, 170)), alpha: Math.max(p, 0) };
  },
});
const up = (x: number) => Math.max(x, 0);
/** `wings`: what carries the thrusters of the stern, if it moves. */
const attitude = (wings?: { port: string; starboard: string }): Moving[] => [
  jet("bow-port", (j) => up(-j.side) + up(-j.turn)), jet("bow-starboard", (j) => up(j.side) + up(j.turn)),
  jet("stern-port", (j) => up(-j.side) + up(j.turn), wings && { inside: wings.port }),
  jet("stern-starboard", (j) => up(j.side) + up(-j.turn), wings && { inside: wings.starboard }),
  jet("retro-port", (j) => j.back), jet("retro-starboard", (j) => j.back),
];
const reactor = [spin("reactor-ring", 9000), pulse(["reactor-glow"], 2200, 0.45)];
/** The same, on a part of the ship that can fold. */
const on = (inside: string, moving: Moving[]) => moving.map((m) => (m.below ? m : { ...m, inside }));
const FIVE_ENGINES = engines("main-port", "main-center", "main-starboard", "pod-port", "pod-starboard");

const DRILL_STEPS = 4, FLUTE_PITCH = 30; // the grooves of the drill repeat every 30 units: sliding looks like turning
const drill: Moving[] = [
  ...Array.from({ length: DRILL_STEPS }, (_, k): Moving => ({
    parts: ["drill-head"], shifted: { part: "drill-flutes", x: (k * FLUTE_PITCH) / DRILL_STEPS }, inside: "drill",
    pose: ({ time, digging }) => ({ alpha: k === (digging ? Math.floor(time / 65) % DRILL_STEPS : 0) ? 1 : 0 }),
  })),
  ...["drill-heat", "drill-sparks"].map((part, k): Moving => ({
    parts: [part], pose: ({ time, digging }) => {
      const strength = flicker(time + 90 * k, 380);
      return { size: 0.8 + 0.5 * strength, alpha: digging ? 0.4 + 0.6 * strength : 0 };
    },
  })),
];

/** Robots 1 and 3 hang from the upper wall of the yard, the others stand on the lower one. */
const robot = (n: number, at: string): Moving[] => {
  const side = n % 2 ? -1 : 1, late = 900 * n, arm = `robot-${n}-arm${at}`, forearm = `robot-${n}-forearm${at}`;
  return [
    { parts: [arm], pose: ({ time }) => ({ turn: side * 0.24 * swing(time + late, 5200) }) },
    { parts: [forearm], inside: arm, pose: ({ time }) => ({ turn: -side * 0.42 * swing(time + late, 3700) }) },
    { parts: [`robot-${n}-torch${at}`], inside: forearm, pose: ({ time }) => ({ alpha: flicker(time + late, 420) }) },
  ];
};
const crane = (part: string, k: number): Moving => ({ parts: [part], pose: ({ time }) => ({ x: 55 * swing(time + 2600 * k, 9000) }) });

/** A construction bay and a foundry. `at` is where they are, at the end of the names of their parts. */
const yard = (at: string): Moving[] => [
  ...["up-1", "up-2", "down-1", "down-2"].map((n, k) => crane(`crane-${n}${at}`, k)),
  ...chase([`departure-lane${at}`], 3, 1600), ...[1, 2, 3, 4].flatMap((n) => robot(n, at)),
];
const foundry = (at: string): Moving[] => [
  ...[1, 2, 3].flatMap((n) => [pulse([`crucible-${n}-glow${at}`], 2400, 0.6), spin(`crucible-${n}-ring${at}`, 20_000)]),
  pulse([`furnace-glow${at}`], 2400, 0.6), spin(`furnace-ring${at}`, 20_000),
];
const station = (dish: string, yards: string[], foundries: string[], more: Moving[] = []): Moving[] => [
  pulse(["radiator-*"], 4200, 0.4), spin(dish, 12_000), ...more, ...yards.flatMap(yard), ...foundries.flatMap(foundry),
  pulse(["docking-port-glow-*"], 1500, 0.35), ...chase(["docking-lights-*"], 3, 1500),
  pulse(["core-glow"], 2600, 0.5), spin("core-ring", 14_000), ...lights(["light-*"], 2),
];

const halo = pulse(["glow"], 5000, 0.72, { below: true });

/** By the name of the drawing. The order counts: the first ones stay under the others. */
export const MOTIONS: Record<string, Moving[]> = {
  Hauler: [...FIVE_ENGINES, ...attitude(), ...reactor, spin("sensor-port", 4000), spin("sensor-starboard", 4000), ...lights(["light-*"], 2)],
  Miner: [...FIVE_ENGINES, ...attitude(), ...reactor, ...drill, ...lights(["light-*"], 2)],
  Founder: [
    ...on("engines", [...FIVE_ENGINES, ...reactor]), ...attitude(), ...on("bow", lights(["light-nose"], 1)),
    pulse(["core-glow"], 2600, 0.5), spin("core-ring", 14_000), pulse(["docking-port-glow-*"], 1500, 0.35),
  ],
  DysonSegment: [
    ...engines("main"), ...attitude({ port: "wing-down", starboard: "wing-up" }), ...reactor, pulse(["radiator-*-glow"], 4200, 0.4), ...chase(["collector-glints"], 3, 2600),
    ...["wing-up", "wing-down"].flatMap((wing) => [
      ...chase([`${wing}-glints`], 3, 2600, { inside: wing }), ...lights([`light-${wing}`], 1, { inside: wing }),
    ]),
  ],
  MegaStation: station("comms-dish", [""], [""], [pulse(["ingot-*"], 3600, 0.4)]),
  MegaStation2: station("comms-dish-left", ["-left", "-right"], [""]),
  MegaStation3: station("comms-dish", ["-up-left", "-down-left", "-up-right", "-down-right"], ["-left", "-right"], [spin("habitat-ring", 60_000)]),
  Sun: [
    halo, spin("corona", 90_000, { below: true }),
    { parts: ["prominence"], below: true, pose: ({ time }) => ({ size: 1.06 - 0.06 * Math.cos((TURN * time) / 6000), alpha: wave(time, 6000, 0.75) }) },
    pulse(["granulation"], 4000, 0.35),
    { parts: ["fine-granulation"], pose: ({ time }) => ({ alpha: wave(time + 2000, 4000, 0.35) }) },
  ],
  Mercury: [halo], Moon: [halo], Europa: [halo], Ganymede: [halo], Callisto: [halo], Saturn: [halo],
  Io: [halo, pulse(["plume-north"], 7000, 0.4, { below: true }), pulse(["plume-south"], 5200, 0.4, { below: true }), pulse(["lava"], 3600, 0.45)],
  Venus: [halo, drift(["clouds"], 16)], Earth: [halo, drift(["clouds"], 16)], Mars: [halo, drift(["clouds"], 16)],
  Uranus: [halo, drift(["clouds"], 16)], Neptune: [halo, drift(["clouds", "cirrus"], 16)],
  Jupiter: [halo, drift(["festoons", "wake", "ovals"], 10)],
};

const FULL_SPEED = 0.3; // units per tick at world scale 1: at this speed the engines look at 63%
const FULL_PUSH = 0.004; // units per tick, each tick, at world scale 1: the same for the attitude thrusters
const LEAST_PUSH = 0.001; // less than this is not worth a jet
const FULL_SPIN = 0.05; // radians per tick

const running = (s: DrawnShip) => s.status === SHIP_STATUS.braking || (s.status === SHIP_STATUS.inFlight && s.route !== null);
/** From 0 to 1, or to -1. */
const level = (x: number, full: number, least = 0) => Math.sign(x) * (1 - Math.exp(-Math.max(Math.abs(x) - least, 0) / full));

/** How strong the main engines of a ship look, from 0 to 1. It follows the speed along the axis of
 * the ship: forward while it gains speed, backwards while it brakes, with its tail ahead. What all
 * orbits have in common does not count, so a ship that arrives has a small flame. */
export function enginePower(s: DrawnShip, init: Init): number {
  if (!running(s)) return 0;
  const r = Math.hypot(s.x, s.y) || 1, orbital = Math.sqrt(starPull(init.bodies) / r); // on a circle at that distance
  const vx = s.vx + (orbital * s.y) / r, vy = s.vy - (orbital * s.x) / r;
  const along = Math.abs(vx * Math.cos(s.heading) + vy * Math.sin(s.heading));
  return level(along, FULL_SPEED * init.setup.worldScale);
}

/** What the attitude thrusters do: all that the main engines cannot, because they only push forward.
 * `spin` is how fast the ship was turning a moment ago: they start a turn, and then they stop it. */
export function attitudeJets(s: DrawnShip, spin: number, init: Init): Jets {
  if (!running(s) && s.state !== "opening") return NO_JETS;
  const c = Math.cos(s.heading), n = Math.sin(s.heading), scale = init.setup.worldScale;
  const push = (a: number) => level(a, FULL_PUSH * scale, LEAST_PUSH * scale);
  return {
    side: push(s.ay * c - s.ax * n),
    turn: level(s.spin - spin, FULL_SPIN, 0.01),
    back: Math.max(push(-s.ax * c - s.ay * n), 0),
  };
}

/** Gravity of the star, times the mass, from anything that orbits it. */
function starPull(bodies: readonly Body[]): number {
  const star = bodies.findIndex((b) => b.kind === "star"), orbit = bodies.find((b) => b.parent === star && b.orbit)?.orbit;
  return orbit ? orbit.n ** 2 * orbit.a ** 3 : 0;
}

// What is heard: which sounds, how loud and from which side, given what happens and what the map shows.
// The player (player.ts) turns it into sound.

import type { Jets } from "./motion.ts";
import type { Point } from "./orbits.ts";
import { SHIP_STATUS, type Performative, type RingState, type Sent, type Snapshot, type WorldEvent } from "./protocol.ts";
import { HAPPENINGS, LOOPS, growth, smooth, type Happening, type Loop } from "./sounds.ts";
import { World, type DrawnShip, type Frame } from "./world.ts";

/** What the map shows: the point in the middle, the pixels in a unit, the size in pixels. */
export interface View { center: Point; zoom: number; width: number; height: number }
export interface Engine { power: number; jets: Jets }
/** Gains go from 0 to 1, sides from -1, left, to 1. `pace` is the speed of a loop: 1 as it was recorded. */
export interface Output {
  play(sound: Happening, gain: number, side: number): void;
  loop(sound: Loop, gain: number, side: number, pace: number): void;
  music(growth: number, paused: boolean): void;
}

interface Heard { gain: number; side: number }
const SILENCE: Heard = { gain: 0, side: 0 };

// From which size on the screen, in pixels, a thing starts to be heard, and at which it is as loud as it gets.
const SHIP_PX = [5, 70] as const; // length
const STATION_PX = [10, 90] as const; // radius
const STAR_PX = [25, 250] as const;
const SHIP_LENGTH = 1.22;

const LOOP_GAIN: Record<Loop, number> = {
  "engine-miner": 0.5, "engine-hauler": 0.6, "engine-collector": 0.5, drill: 0.6, welding: 0.8, station: 0.8, star: 0.8,
};
const LOOP_NAMES = Object.keys(LOOPS) as Loop[];
const UPDATE_MS = 100; // the loops do not need 60 Hz
const SNAPSHOTS_PER_SECOND = 10; // of the server
const TOUCHDOWN = 1.05; // seconds of "landing" before the legs reach the ground
const JET_ON = 0.35, JET_OFF = 0.15; // strength of the attitude thrusters at which a puff starts, and is over
const BUSY_SPEED = 5; // above it, too much happens to hear it all

const SAID: Record<Performative, Happening> = {
  cfp: "say-call", request: "say-call", propose: "say-propose", "accept-proposal": "say-accept", agree: "say-accept",
  refuse: "say-reject", "reject-proposal": "say-reject", inform: "say-inform",
  failure: "say-failure", cancel: "say-failure", "not-understood": "say-failure",
};
/** Landings, departures and foundings are not here: `Soundscape.changes` hears them in the state of the ships. */
const HAPPENED: Partial<Record<WorldEvent["kind"], Happening>> = {
  docking: "docking", transfer: "cargo", exchange: "energy", braking: "warning", derelict: "derelict", impact: "impact",
  contact: "contact", built: "built", upgraded: "upgraded", installed: "collector",
};

/** How a thing is heard, from its place and its size on the screen. It fades past the edges. */
export function heard(p: Point, sizePx: number, [least, full]: readonly [number, number], reach: number, v: View): Heard {
  if (sizePx <= least) return SILENCE;
  const x = ((p.x - v.center.x) * v.zoom) / (v.width / 2), y = ((p.y - v.center.y) * v.zoom) / (v.height / 2);
  const out = Math.max(Math.abs(x) - reach / (v.width / 2), Math.abs(y) - reach / (v.height / 2)); // 1 at the edge
  return {
    gain: smooth(0, Math.log(full / least), Math.log(sizePx / least)) * (1 - smooth(0.8, 1.5, out)),
    side: 0.7 * Math.min(Math.max(x, -1), 1),
  };
}

export class Soundscape {
  private readonly world: World;
  private readonly output: Output;
  private view: View | null = null; // null while the map is hidden
  private stopped = false;
  private ships = new Map<number, DrawnShip>(); // of the last frame
  private bodies: Point[] = [];
  private readonly puffing = new Set<number>();
  private readonly landing = new Set<number>();
  private readonly played = new Map<string, number>(); // when, in ms
  private updated = -Infinity;
  private speed = 1;
  private growth = 0;

  constructor(world: World, output: Output) {
    this.world = world;
    this.output = output;
  }

  snapshot(s: Snapshot): void {
    this.speed = s.speed;
    this.output.music(this.growth, s.paused);
  }

  ring(r: RingState): void {
    this.growth = growth(r.slots.filter((s) => s && s[2] >= 0).length, r.slots.length);
  }

  event(e: WorldEvent, now: number): void {
    const sound = HAPPENED[e.kind];
    if (!sound) return;
    const body = "body" in e.data ? this.world.init.bodies.findIndex((b) => b.name === (e.data as { body: string }).body) : -1;
    this.happen(sound, this.ships.get(e.ship) ?? this.bodies[body], now);
  }

  message(m: Sent, now: number): void {
    const who = World.whoIs(m.message.sender, this.world.init);
    this.happen(SAID[m.message.performative], who?.type === "body" ? this.bodies[who.id] : who ? this.ships.get(who.id) : undefined, now, "message");
  }

  /** What the map shows now. */
  frame(f: Frame, view: View, engines: ReadonlyMap<number, Engine>, now: number): void {
    if (this.stopped) return;
    this.view = view;
    if (now - this.updated < UPDATE_MS) return;
    this.updated = now;
    const before = this.ships;
    this.ships = new Map(f.ships.map((s) => [s.id, s]));
    this.bodies = f.bodies;
    if (!f.paused) for (const s of f.ships) this.changes(before.get(s.id), s, f.tick, engines.get(s.id), now);
    this.loops(f, view, engines);
    this.output.music(this.growth, f.paused); // in pause there are no snapshots
  }

  /** The map is hidden: only what is heard from afar is left. */
  hide(): void {
    this.view = null;
    for (const name of LOOP_NAMES) this.output.loop(name, 0, 0, 1);
  }

  /** Nothing more is known of this world: the server is gone, or the simulation is over. */
  stop(): void {
    this.stopped = true;
    this.hide();
    this.output.music(this.growth, true);
  }

  private hearShip(p: Point): Heard {
    const v = this.view, length = SHIP_LENGTH * (v?.zoom ?? 0);
    return v ? heard(p, length, SHIP_PX, length / 2, v) : SILENCE;
  }

  /** Play a sound, unless the same one, or one of the same group, has just been heard. */
  private happen(sound: Happening, at: Point | undefined, now: number, group: string = sound): void {
    const { every, afar } = HAPPENINGS[sound], { gain, side } = at ? this.hearShip(at) : SILENCE, total = afar + (1 - afar) * gain;
    if (total < 0.02) return;
    const wait = 1000 * every * Math.max(1, Math.sqrt(this.speed / BUSY_SPEED));
    if (now - (this.played.get(group) ?? -Infinity) < wait) return;
    this.played.set(group, now);
    this.output.play(sound, total, side);
  }

  private changes(old: DrawnShip | undefined, s: DrawnShip, tick: number, engine: Engine | undefined, now: number): void {
    const { bodies, ships } = this.world.init, hull = ships[s.id]?.hull, left = old && old.status !== s.status && s.status === SHIP_STATUS.inFlight;
    if (left && old.status === SHIP_STATUS.docked) this.happen("undocking", s, now);
    if (left && old.status === SHIP_STATUS.parked && hull === "miner" && bodies[old.parkedAt]?.kind === "asteroid") this.happen("takeoff", s, now);
    if (old && old.state !== "opening" && s.state === "opening") this.happen("founded", s, now);

    // the engines hold the ship before it touches the ground
    const lands = hull === "miner" && s.route && s.route.partner < 0 && s.route.ringSlot < 0 && bodies[s.route.target]?.kind === "asteroid";
    if (!lands) this.landing.delete(s.id);
    else if (!this.landing.has(s.id) && s.route!.arrival - tick < TOUCHDOWN * SNAPSHOTS_PER_SECOND * this.speed) {
      this.landing.add(s.id);
      this.happen("landing", s, now);
    }

    const push = engine ? Math.max(Math.abs(engine.jets.side), Math.abs(engine.jets.turn), engine.jets.back) : 0;
    if (push < JET_OFF) this.puffing.delete(s.id);
    else if (push > JET_ON && !this.puffing.has(s.id)) {
      this.puffing.add(s.id);
      this.happen("thruster", s, now);
    }
  }

  /** One voice for each kind of loop, however many ships there are: louder with more of them, and on their side. */
  private loops(f: Frame, view: View, engines: ReadonlyMap<number, Engine>): void {
    const sums = Object.fromEntries(LOOP_NAMES.map((n) => [n, { power: 0, side: 0, pace: 0 }])) as Record<Loop, { power: number; side: number; pace: number }>;
    const add = (name: Loop, { gain, side }: Heard, strength = 1, pace = 1) => {
      const power = (gain * strength) ** 2, sum = sums[name];
      sum.power += power;
      sum.side += power * side;
      sum.pace += power * pace;
    };
    const { init } = this.world;
    if (!f.paused) {
      for (const s of f.ships) {
        if (s.status === SHIP_STATUS.installed || s.status === SHIP_STATUS.lost) continue;
        const power = engines.get(s.id)?.power ?? 0, digging = s.state === "digging" && s.opening === 1;
        if (power < 0.02 && !digging) continue;
        const h = this.hearShip(s), hull = init.ships[s.id]?.hull;
        if (h.gain === 0) continue;
        if (digging) add("drill", h);
        else add(hull === "miner" ? "engine-miner" : hull === "collector" ? "engine-collector" : "engine-hauler", h, power, 0.82 + 0.3 * power);
      }
      const place = (id: number, size: readonly [number, number]) => {
        const r = init.bodies[id]!.radius * view.zoom;
        return heard(f.bodies[id]!, r, size, r, view);
      };
      for (const { body, works, refit } of f.stations) {
        const h = place(body, STATION_PX);
        add("station", h);
        if (works.length > 0 || refit !== null) add("welding", h);
      }
      const star = init.bodies.findIndex((b) => b.kind === "star");
      if (star >= 0) add("star", place(star, STAR_PX));
    }
    for (const name of LOOP_NAMES) {
      const { power, side, pace } = sums[name];
      this.output.loop(name, LOOP_GAIN[name] * Math.min(Math.sqrt(power), 1.2), power && side / power, power ? pace / power : 1);
    }
  }
}

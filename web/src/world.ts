import { OPENING, along } from "./opening.ts";
import { bodyPositions, hermite, type Point } from "./orbits.ts";
import {
  SHIP_STATUS, type Beacon, type Init, type NewBody, type Route, type Sent, type ShipInfo, type ShipRow, type ShipState, type Snapshot,
  type Station, type WorldEvent,
} from "./protocol.ts";

export type Selection = { type: "body" | "ship"; id: number } | null;
export interface DrawnShip extends Point {
  id: number; heading: number; status: number; vx: number; vy: number; speed: number;
  ax: number; ay: number; spin: number; // how the speed and the heading change, per tick
  energy: number; load: number; parkedAt: number; opening: number; partner: number; route: Route | null;
  state: ShipState | null;
}
export interface Frame { tick: number; paused: boolean; bodies: Point[]; ships: DrawnShip[]; harvested: number; power: number; stations: Station[] }
/** A message and when it reached the browser, in ms: the map shows it for a moment. */
export interface Heard extends Sent { at: number }

const MESSAGES_KEPT = 2000;

const nearest = (angle: number) => Math.atan2(Math.sin(angle), Math.cos(angle));
/** The heading of a ship. A founder that opens turns to the right, as the drawings of the stations are. */
const facing = (r: ShipRow) => (r[12] === "opening" ? nearest(r[5]) * (1 - along(OPENING.turn, r[10])) : r[5]);

/** Keeps the last two snapshots and rebuilds the world between them. */
export class World {
  init: Init; // another object when a body is added or changes
  readonly messages: Heard[] = []; // the latest ones, oldest first
  readonly beacons = new Map<number, Beacon>(); // by asteroid
  readonly marks = new Map<number, number>(); // by asteroid, the tick of the last one
  private readonly routes = new Map<number, Route>();
  private readonly founded = new Map<number, Selection>(); // the station that each founder has become
  private from: Snapshot | null = null;
  private to: Snapshot | null = null;
  private arrival = 0;
  private duration = 100; // ms between the last two snapshots

  constructor(init: Init) { this.init = init; }

  receive(s: Snapshot, now: number): void {
    if (this.to && s.tick > this.to.tick) {
      this.duration = Math.min(Math.max(now - this.arrival, 50), 250);
      this.from = this.to;
    } else {
      this.from = s; // pause or speed change: there is no stretch to travel
    }
    this.arrival = now;
    this.to = s;
  }

  addShip({ id, hull, radius }: ShipInfo): void { this.init.ships[id] = { id, hull, radius }; }

  setBody({ id, body }: NewBody): void {
    const bodies = [...this.init.bodies];
    bodies[id] = body;
    this.init = { ...this.init, bodies };
  }

  setRoute(r: Route): void { this.routes.set(r.ship, r); }

  hear(m: Sent, now: number): void {
    this.messages.push({ ...m, at: now });
    if (this.messages.length > 2 * MESSAGES_KEPT) this.messages.splice(0, MESSAGES_KEPT);
  }

  /** Whose agent it is, from the name it has in the messages: a station has the one of its body,
   * a ship its kind and a number that counts from 1, as in "miner-3". */
  static whoIs(agent: string, init: Init): Selection {
    const id = init.bodies.findIndex((b) => b.kind === "station" && b.name === agent);
    return id >= 0 ? { type: "body", id } : { type: "ship", id: Number(agent.slice(agent.lastIndexOf("-") + 1)) - 1 };
  }

  /** Whatever happens to a ship on its way, its trip is over. Contacts only delay it,
   * and without its partner it goes on until it has another one. */
  handle(e: WorldEvent): void {
    if (e.kind !== "contact" && e.kind !== "partner_left") this.routes.delete(e.ship);
    if (e.kind === "founded") this.founded.set(e.ship, World.whoIs(e.data.body, this.init));
  }

  /** Who looks at a founder goes on with the station that it has become. */
  current(s: Selection): Selection { return (s?.type === "ship" && this.founded.get(s.id)) || s; }

  frame(now: number): Frame | null {
    const { from, to } = this;
    if (!from || !to) return null;
    const u = Math.min((now - this.arrival) / this.duration, 1);
    const dt = to.tick - from.tick, tick = from.tick + u * dt;
    const before = new Map(from.ships.map((r) => [r[0], r]));
    return {
      tick, paused: to.paused, harvested: to.harvested, power: to.power, stations: to.stations,
      bodies: bodyPositions(this.init.bodies, tick),
      ships: to.ships.filter((r) => r[6] !== SHIP_STATUS.founded).map((r) => this.ship(before.get(r[0]) ?? r, r, dt, u)),
    };
  }

  private ship(r0: ShipRow, r1: ShipRow, dt: number, u: number): DrawnShip {
    const heading = facing(r0), turn = nearest(facing(r1) - heading);
    const change = (k: 3 | 4) => (dt > 0 ? (r1[k] - r0[k]) / dt : 0);
    const lost = r1[6] === SHIP_STATUS.lost;
    return {
      id: r1[0],
      x: lost ? r1[1] : hermite(r0[1], r0[3], r1[1], r1[3], dt, u),
      y: lost ? r1[2] : hermite(r0[2], r0[4], r1[2], r1[4], dt, u),
      heading: heading + turn * u,
      status: r1[6],
      vx: r0[3] + (r1[3] - r0[3]) * u,
      vy: r0[4] + (r1[4] - r0[4]) * u,
      speed: Math.hypot(r1[3], r1[4]),
      ax: change(3), ay: change(4), spin: dt > 0 ? turn / dt : 0,
      energy: r1[7],
      load: r1[8],
      parkedAt: r1[9],
      opening: r0[10] + (r1[10] - r0[10]) * u,
      partner: r1[11],
      route: this.routes.get(r1[0]) ?? null,
      state: r1[12],
    };
  }
}

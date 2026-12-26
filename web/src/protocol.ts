// Messages exchanged with hive_orbit/server/session.py. Change them together.

export const PROTOCOL_VERSION = 16;

export interface Orbit { a: number; e: number; omega: number; m0: number; n: number }

export type BodyKind = "star" | "planet" | "moon" | "asteroid" | "station" | "site"; // site: where a station is about to be
export type SpectralClass = "C" | "S" | "M";

export interface Body {
  name: string;
  kind: BodyKind;
  radius: number;
  level: number | null; // of a station, from 1 to 3
  keepOutRadius: number;
  parent: number; // -1 = none
  color: string | null;
  spectralClass: SpectralClass | null;
  shapeSeed: number | null;
  tilt: number; // of the drawing of an asteroid with respect to the star, so that ships land on what is drawn
  mirror: 1 | -1;
  orbit: Orbit | null;
}

export interface Ring { parent: number; radius: number; slotCount: number; n: number }

export interface ShipInfo { id: number; hull: string; radius: number }

/** The initial parameters of a simulation. A saved scenario, and a file, hold nothing else. */
export interface Setup {
  name: string; // empty = the one of the world
  world: string; seed: number; worldScale: number;
  stations: number; ships: { miner: number; hauler: number }; // shared by all the stations
  stock: { metal: number; silicate: number; energy: number }; // of each station, or of all with `stations.shared_stock`
  slots: number; // of the Dyson ring
  settings: Record<string, Setting>; // what it changes in the parameters of the world, by path: see hive_orbit/settings
}

export type Setting = number | boolean | number[];

/** A parameter of a world, with its value there: see `describe` in hive_orbit/settings/fields.py. */
export type Parameter =
  | { path: string; kind: "switch"; value: boolean }
  | { path: string; kind: "number"; value: number; min: number; max: number; whole: boolean; unit: string }
  | { path: string; kind: "numbers"; value: number[]; min: number; max: number; whole: boolean; unit: string };

/** A scenario file of the server, and the values that it allows. Lengths are at world scale 1. */
export interface WorldInfo {
  defaults: Setup;
  minWorldScale: number; maxStations: number; shipsPerStation: number;
  ringRadius: number; slotPitch: number; minSlots: number; // pitch: between two slots side by side, at any scale
  bodies: { name: string; kind: BodyKind; radius: number; parent: string | null; color: string | null; orbit: Omit<Orbit, "n"> | null }[];
  belts: [number, number][]; // from the nearest to the farthest orbit
  parameters: Parameter[];
}

export interface Save { id: string; setup: Setup }

/** The setup page: no simulation is under way. */
export interface SetupPage { type: "setup"; protocol: number; setup: Setup; worlds: WorldInfo[]; saves: Save[] }
export interface Saves { type: "saves"; saves: Save[] }

export interface Init {
  type: "init"; protocol: number; setup: Setup; speeds: number[]; boundary: number;
  bodies: Body[]; ring: Ring | null;
  ships: ShipInfo[];
  shipFields: string[];
}

/** id, x, y, vx, vy, heading, status, energy (0-1), load (0-1), body it is parked at (-1 = none),
 * opening of the panels of a collector, of the legs and the drill of a miner, or of a founder into a station (0-1),
 * ship it is beside, or going to (-1 = none), what its agent is doing (null once it is lost) */
export type ShipRow = [
  number, number, number, number, number, number, number, number, number, number, number, number, ShipState | null,
];
/** See `State` in hive_orbit/agents/ships/ship.py. */
export type ShipState =
  | "idle" | "homeward" | "queueing" | "assigned" | "docking" | "docked" | "leaving" | "stranded"
  | "exploring" | "to-site" | "digging" | "full"
  | "patrolling" | "listening" | "to-miner" | "loading" | "to-rescue"
  | "to-ring" | "installed"
  | "to-place" | "opening";
export const SHIP_STATUS = { inFlight: 0, lost: 1, parked: 2, docked: 3, braking: 4, derelict: 5, installed: 6, founded: 7 } as const;

/** Planned path of a ship: points are [tick, x, y]. It ends at a body, beside another ship
 * or in a slot of the Dyson ring. */
export interface Route {
  type: "route"; ship: number; target: number; partner: number; ringSlot: number;
  arrival: number; points: [number, number, number][];
}

/** Who holds each slot of the ring: the collector, the body of the station that built it (-1 = unknown)
 * and the tick of its arrival (-1 = on its way). Then the arcs that the stations have reserved for
 * their next collector: station, first slot, how many slots. */
export interface RingState {
  type: "ring"; slots: ([ship: number, builder: number, installed: number] | null)[];
  arcs: [station: number, first: number, slots: number][];
}

/** Of a station: `waited` adds up the length of its queue at every tick, the last three are the ships built so far. */
export type StationRow = [
  waited: number, energy: number, metal: number, silicate: number, miners: number, haulers: number, collectors: number,
];
/** Statistics at a tick. Stations come in the order of the bodies. */
export type StatRow = [
  tick: number, power: number, harvested: number, miners: number, haulers: number, collectors: number,
  minedMetal: number, minedSilicate: number, deliveredMetal: number, deliveredSilicate: number, stations: StationRow[],
];
export interface Stats { type: "stats"; first: number; rows: StatRow[] } // first: how many rows come before these

/** What a MegaStation owns, what it wants to build next, and what is in its bays with how far it is (0-1). Those are
 * hulls, or "upgrade" for its next level. `refit` is how far it is with changing shape, if it is closed to do so. */
export interface Station {
  body: number; metal: number; silicate: number; energy: number; goal: string | null;
  works: [what: string, progress: number][]; refit: number | null;
}

export interface Snapshot {
  type: "snapshot"; tick: number; paused: boolean; speed: number; ships: ShipRow[];
  harvested: number; power: number; // energy gathered by the ring so far, and per tick
  stations: Station[];
}

/** A FIPA-ACL message between two or more agents, with the names of the standard (see hive_orbit/agents/messages/acl.py). */
export interface AclMessage {
  performative: Performative; sender: string; receiver: string[]; content: Content;
  "conversation-id": string; protocol?: string; "reply-with"?: string; "in-reply-to"?: string; "reply-by"?: number;
}
export type Performative =
  | "cfp" | "propose" | "refuse" | "accept-proposal" | "reject-proposal"
  | "request" | "agree" | "inform" | "failure" | "cancel" | "not-understood";
export interface Cargo { metal: number; silicate: number }
export type Reason =
  | "no-hold" | "low-energy" | "no-route" | "not-worth-it" | "busy" | "gone" | "late" | "outbid" | "taken" | "not-understood";
/** The contents that agents exchange (see hive_orbit/agents/messages/ontology.py). */
export type Content =
  | { action: "pick-up"; asteroid: string; cargo: Cargo; rate: number; energy: number }
  | { action: "rescue"; ship: string; cargo: Cargo; energy: number }
  | { action: "dock"; station: string; cargo: Cargo; energy: number }
  | { action: "found"; station: string; place: string }
  | { action: "fill-arc"; station: string; first: number; slots: number; built: number }
  | { predicate: "need"; station: string; metal: number; silicate: number; queue: number; terminals: number; tick: number }
  | { predicate: "site-report"; sites: unknown[]; marks: unknown[] }
  | { concept: "terminal"; number: number }
  | { concept: "offer"; arrival: number; cargo: number; energy: number }
  | { concept: "reason"; code: Reason };
export interface Sent { type: "message"; tick: number; message: AclMessage }

/** What a miner has written on the beacon of an asteroid. */
export interface Beacon { type: "beacon"; body: number; grade: number; remaining: number; waiting: number; tick: number }
/** The last tick at which a hauler was waiting at an asteroid: its mark keeps the others away until it evaporates. */
export interface Mark { type: "mark"; body: number; tick: number }

export type WorldEvent = { type: "event"; tick: number; ship: number } & (
  | { kind: "impact"; data: { body: string } }
  | { kind: "arrival" | "docking" | "built" | "founded"; data: { body: string } }
  | { kind: "upgraded"; data: { body: string; level: number } } // no ship: -1
  | { kind: "installed"; data: { slot: number } }
  | { kind: "opened"; data: Record<string, never> }
  | { kind: "meeting" | "partner_left"; data: { other: number } }
  | { kind: "exchange" | "transfer"; data: { other: number; energy: number; cargo: number } }
  | { kind: "contact"; data: { speed: number; body?: string; other?: number } }
  | { kind: "left_world" | "braking" | "derelict"; data: Record<string, never> }
);
export type ErrorCode =
  | "invalid_command" | "unknown_scenario" | "invalid_name" | "invalid_seed" | "invalid_world_scale" | "invalid_stations"
  | "invalid_ships" | "invalid_stock" | "invalid_slots" | "invalid_settings"
  | "invalid_session" | "other_version" | "no_answer"; // the last one comes from the browser itself
export interface ServerError { type: "error"; code: ErrorCode }
/** A ship built after `init`. */
export type NewShip = { type: "ship" } & ShipInfo;
/** A body added after `init`, or one that has changed: a site that is now a station. */
export interface NewBody { type: "body"; id: number; body: Body }
export type Message =
  | SetupPage | Saves | Init | RingState | Stats | NewShip | NewBody | Snapshot | Route | WorldEvent | Sent | Beacon | Mark | ServerError;

/** What GET /statistics gives: all that has been measured. Each list has one value for each measure, every 50 ticks.
 * `measures` are the REPORTERS of hive_orbit/simulation/metrics.py, `stations` its STATION_COLUMNS. */
export interface Report {
  protocol: number; tick: number; setup: Setup; slots: number;
  measures: Record<string, number[]> & { tick: number[] };
  stations: Record<string, (number | string)[]>; // one row for each station and measure
  messages: Partial<Record<Performative, number>>; undelivered: number; // sent so far, and those that found nobody in range
  events: Record<string, number>; // how many of each kind so far
  news: WorldEvent[]; hulls: Record<string, string>; // the hulls of the ships that they are about
  parameters: (Parameter & { initial: Setting })[]; // initial: in the world, before the changes of the setup
}

export type Command =
  | { command: "pause"; value: boolean }
  | { command: "speed"; value: number }
  | { command: "start" | "save"; setup: Setup }
  | { command: "delete"; id: string }
  | { command: "exit" };

// Messages exchanged with server/session.py. Change them together.

export const PROTOCOL_VERSION = 9;

export interface Orbit { a: number; e: number; omega: number; m0: number; n: number }

export type BodyKind = "star" | "planet" | "moon" | "asteroid" | "station";
export type SpectralClass = "C" | "S" | "M";

export interface Body {
  name: string;
  kind: BodyKind;
  radius: number;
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

export interface Init {
  type: "init"; protocol: number; scenario: string; scenarios: string[];
  speeds: number[]; seed: number; worldScale: number; minWorldScale: number; boundary: number;
  stations: number; maxStations: number; // how many there are, and how many the scenario has room for
  bodies: Body[]; ring: Ring | null;
  ships: ShipInfo[];
  shipFields: string[];
}

/** id, x, y, vx, vy, heading, status, energy (0-1), load (0-1), body it is parked at (-1 = none),
 * opening of the panels of a collector, or of the legs and the drill of a miner (0-1),
 * ship it is beside, or going to (-1 = none), what its agent is doing (null once it is lost) */
export type ShipRow = [
  number, number, number, number, number, number, number, number, number, number, number, number, ShipState | null,
];
/** See `State` in agents/ship.py. */
export type ShipState =
  | "idle" | "homeward" | "queueing" | "assigned" | "docking" | "docked" | "leaving" | "stranded"
  | "exploring" | "to-site" | "digging" | "full"
  | "patrolling" | "listening" | "to-miner" | "loading" | "to-rescue"
  | "to-ring" | "installed";
export const SHIP_STATUS = { inFlight: 0, lost: 1, parked: 2, docked: 3, braking: 4, derelict: 5, installed: 6 } as const;

/** Planned path of a ship: points are [tick, x, y]. It ends at a body, beside another ship
 * or in a slot of the Dyson ring. */
export interface Route {
  type: "route"; ship: number; target: number; partner: number; ringSlot: number;
  arrival: number; points: [number, number, number][];
}

/** What a MegaStation owns, and the hull it wants to build next. */
export interface Station { body: number; metal: number; silicate: number; energy: number; goal: string | null }

export interface Snapshot {
  type: "snapshot"; tick: number; paused: boolean; speed: number; ships: ShipRow[];
  harvested: number; power: number; // energy gathered by the ring so far, and per tick
  stations: Station[];
}

/** A FIPA-ACL message between two or more agents, with the names of the standard (see agents/acl.py). */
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
/** The contents that agents exchange (see agents/ontology.py). */
export type Content =
  | { action: "pick-up"; asteroid: string; cargo: Cargo; rate: number; energy: number }
  | { action: "rescue"; ship: string; cargo: Cargo; energy: number }
  | { action: "dock"; station: string; cargo: Cargo; energy: number }
  | { action: "fill-arc"; station: string; first: number; slots: number; built: number }
  | { predicate: "need"; station: string; metal: number; silicate: number; queue: number; tick: number }
  | { predicate: "site-report"; sites: unknown[] }
  | { concept: "terminal"; number: number }
  | { concept: "offer"; arrival: number; cargo: number; energy: number }
  | { concept: "reason"; code: Reason };
export interface Sent { type: "message"; tick: number; message: AclMessage }

/** What a miner has written on the beacon of an asteroid. */
export interface Beacon { type: "beacon"; body: number; grade: number; remaining: number; waiting: number; tick: number }

export type WorldEvent = { type: "event"; tick: number; ship: number } & (
  | { kind: "impact"; data: { body: string } }
  | { kind: "arrival" | "docking" | "built"; data: { body: string } }
  | { kind: "installed"; data: { slot: number } }
  | { kind: "opened"; data: Record<string, never> }
  | { kind: "meeting" | "partner_left"; data: { other: number } }
  | { kind: "exchange" | "transfer"; data: { other: number; energy: number; cargo: number } }
  | { kind: "contact"; data: { speed: number; body?: string; other?: number } }
  | { kind: "left_world" | "braking" | "derelict"; data: Record<string, never> }
);
export type ErrorCode = "invalid_command" | "unknown_scenario" | "invalid_seed" | "invalid_world_scale" | "invalid_stations";
export interface ServerError { type: "error"; code: ErrorCode }
/** A ship built after `init`. */
export type NewShip = { type: "ship" } & ShipInfo;
export type Message = Init | NewShip | Snapshot | Route | WorldEvent | Sent | Beacon | ServerError;

export type Command =
  | { command: "pause"; value: boolean }
  | { command: "speed"; value: number }
  | { command: "restart"; scenario?: string; seed?: number; worldScale?: number; stations?: number };

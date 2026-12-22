// Messages exchanged with server/session.py. Change them together.

export const PROTOCOL_VERSION = 4;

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
  orbit: Orbit | null;
}

export interface Ring { parent: number; radius: number; slotCount: number; n: number }

export interface Init {
  type: "init"; protocol: number; scenario: string; scenarios: string[];
  speeds: number[]; seed: number; worldScale: number; minWorldScale: number; boundary: number;
  bodies: Body[]; ring: Ring | null;
  ships: { id: number; hull: string; radius: number }[];
  shipFields: string[];
}

/** id, x, y, vx, vy, heading, status, energy (0-1), load (0-1), body it is parked at (-1 = none) */
export type ShipRow = [number, number, number, number, number, number, number, number, number, number];
export const SHIP_STATUS = { inFlight: 0, lost: 1, parked: 2, docked: 3, braking: 4, derelict: 5 } as const;

/** Planned path of a ship: points are [tick, x, y]. It ends at a body or beside another ship. */
export interface Route {
  type: "route"; ship: number; target: number; partner: number; arrival: number; points: [number, number, number][];
}

export interface Snapshot {
  type: "snapshot"; tick: number; paused: boolean; speed: number; ships: ShipRow[];
}
export type WorldEvent = { type: "event"; tick: number; ship: number } & (
  | { kind: "impact"; data: { body: string } }
  | { kind: "arrival" | "docking"; data: { body: string } }
  | { kind: "meeting"; data: { other: number } }
  | { kind: "exchange"; data: { other: number; energy: number; cargo: number } }
  | { kind: "contact"; data: { speed: number; body?: string; other?: number } }
  | { kind: "left_world" | "braking" | "derelict"; data: Record<string, never> }
);
export type ErrorCode = "invalid_command" | "unknown_scenario" | "invalid_seed" | "invalid_world_scale";
export interface ServerError { type: "error"; code: ErrorCode }
export type Message = Init | Snapshot | Route | WorldEvent | ServerError;

export type Command =
  | { command: "pause"; value: boolean }
  | { command: "speed"; value: number }
  | { command: "restart"; scenario?: string; seed?: number; worldScale?: number };

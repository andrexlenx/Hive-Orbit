// Messages exchanged with server/session.py. Change them together.

export const PROTOCOL_VERSION = 3;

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
  speeds: number[]; seed: number; worldScale: number; boundary: number;
  bodies: Body[]; ring: Ring | null;
  ships: { id: number; hull: string; radius: number }[];
  shipFields: string[];
}

/** id, x, y, vx, vy, heading, status, energy (0-1), load (0-1), body it is parked at (-1 = none) */
export type ShipRow = [number, number, number, number, number, number, number, number, number, number];
export const SHIP_LOST = 1;
export const SHIP_PARKED = 2;

/** Planned path of a ship: points are [tick, x, y]. */
export interface Route {
  type: "route"; ship: number; target: number; arrival: number; points: [number, number, number][];
}

export interface Snapshot {
  type: "snapshot"; tick: number; paused: boolean; speed: number; ships: ShipRow[];
}
export type WorldEvent = { type: "event"; tick: number; ship: number } & (
  | { kind: "impact"; data: { body: string } }
  | { kind: "arrival"; data: { body: string } }
  | { kind: "left_world" | "out_of_energy"; data: Record<string, never> }
);
export type ErrorCode = "invalid_command" | "unknown_scenario" | "invalid_seed" | "invalid_world_scale";
export interface ServerError { type: "error"; code: ErrorCode }
export type Message = Init | Snapshot | Route | WorldEvent | ServerError;

export type Command =
  | { command: "pause"; value: boolean }
  | { command: "speed"; value: number }
  | { command: "restart"; scenario?: string; seed?: number; worldScale?: number };

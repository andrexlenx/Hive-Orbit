// Messages exchanged with server/session.py. Change them together.

export const PROTOCOL_VERSION = 2;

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

/** id, x, y, vx, vy, heading, status */
export type ShipRow = [number, number, number, number, number, number, number];
export const SHIP_LOST = 1;

export interface Snapshot {
  type: "snapshot"; tick: number; paused: boolean; speed: number; ships: ShipRow[];
}
export type WorldEvent = { type: "event"; tick: number; ship: number } & (
  | { kind: "impact"; data: { body: string } }
  | { kind: "left_world"; data: Record<string, never> }
);
export type ErrorCode = "invalid_command" | "unknown_scenario" | "invalid_seed" | "invalid_world_scale";
export interface ServerError { type: "error"; code: ErrorCode }
export type Message = Init | Snapshot | WorldEvent | ServerError;

export type Command =
  | { command: "pause"; value: boolean }
  | { command: "speed"; value: number }
  | { command: "restart"; scenario?: string; seed?: number; worldScale?: number };

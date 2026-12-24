// The Dyson ring as the page about it shows it: still, one sector for each slot.

import type { RingState } from "./protocol.ts";

/** A slot with a collector, one kept for a collector, or one that nobody has. `station` is an index
 * among the stations, -1 if none. */
export interface Slot { state: "lit" | "reserved" | "free"; station: number; ship: number; installed: number }

/** `stations` are the bodies of the stations, in order. */
export function ringSlots(ring: RingState, stations: readonly number[]): Slot[] {
  const out: Slot[] = ring.slots.map((s) => {
    if (!s) return { state: "free", station: -1, ship: -1, installed: -1 };
    const [ship, builder, installed] = s;
    return { state: installed >= 0 ? "lit" : "reserved", station: stations.indexOf(builder), ship, installed };
  });
  for (const [body, first, count] of ring.arcs) {
    for (let k = first; k < first + count; k++) { // an arc can go past the last slot
      const slot = out[k % out.length];
      if (slot?.state === "free") Object.assign(slot, { state: "reserved", station: stations.indexOf(body) });
    }
  }
  return out;
}

/** A slice of the ring between two radii, for an SVG path. Angles go counter-clockwise. */
export function sector(inner: number, outer: number, from: number, to: number): string {
  const p = (r: number, a: number) => `${(r * Math.cos(a)).toFixed(2)} ${(-r * Math.sin(a)).toFixed(2)}`;
  return `M${p(inner, from)}A${inner} ${inner} 0 0 0 ${p(inner, to)}L${p(outer, to)}A${outer} ${outer} 0 0 1 ${p(outer, from)}Z`;
}

/** The slot in the direction of a point, with y that points down as on the screen. */
export function slotAt(x: number, y: number, count: number): number {
  const turn = 2 * Math.PI, a = (Math.atan2(-y, x) + turn) % turn;
  return Math.min(count - 1, Math.floor((a / turn) * count));
}

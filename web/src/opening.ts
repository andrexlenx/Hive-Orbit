// How a founder becomes a station on the map. Its opening goes from 0 to 1, and each step takes a
// stretch of it. At 1 the station takes its place, already whole.

/** From where to where, in the opening of a ship. */
export type Stretch = readonly [from: number, to: number];

export const OPENING = {
  turn: [0, 0.12], // stations all face the same way
  arms: [0.08, 0.2], panels: [0.18, 0.3],
  stow: [0.36, 0.43], // the panels again
  strip: [0.4, 0.48], // engines and bow, under the core
  /** What `data-stage` counts in the drawing of the station: core, docks, foundry, shipyard, services. */
  stages: [[0.4, 0.5], [0.5, 0.62], [0.62, 0.75], [0.75, 0.88], [0.88, 0.98]],
} as const satisfies Record<string, Stretch | readonly Stretch[]>;

/** How much of a stretch is done, from 0 to 1. It starts and stops gently. */
export function along([from, to]: Stretch, at: number): number {
  const t = Math.min(Math.max((at - from) / (to - from), 0), 1);
  return t * t * (3 - 2 * t);
}

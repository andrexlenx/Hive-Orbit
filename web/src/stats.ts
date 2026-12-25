// What the charts show, from the rows that the server sends.

import type { StatRow } from "./protocol.ts";

export const QUEUE_ROWS = 4; // the length of the queue is a mean over these: 200 ticks
const POINTS = 600; // of a line: more would not show

/** The rows of the last `ticks` ticks, or all of them if it is 0. */
export function latest(rows: readonly StatRow[], ticks: number): readonly StatRow[] {
  const end = rows.at(-1)?.[0] ?? 0;
  return ticks > 0 ? rows.filter((r) => r[0] >= end - ticks) : rows;
}

/** At most POINTS rows, evenly spaced, with the last one always there. */
export function thin<T>(rows: readonly T[], most = POINTS): T[] {
  const step = Math.ceil(rows.length / most);
  return rows.filter((_, k) => (rows.length - 1 - k) % step === 0);
}

/** Mean length of the queue of each station, for each row. A new station has no earlier rows: 0. */
export function queues(rows: readonly StatRow[]): number[][] {
  return rows.map((row, k) => {
    const before = rows[Math.max(0, k - QUEUE_ROWS)]!, ticks = row[0] - before[0];
    return row[10].map((s, i) => (ticks > 0 ? (s[0] - (before[10][i]?.[0] ?? 0)) / ticks : 0));
  });
}

/** Values for the lines of an axis: from 0 to the first one above `top`, about four of them. */
export function axis(top: number, whole: boolean): number[] {
  const rough = Math.max(top, 1e-9) / 4, power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((k) => k * power).find((s) => s >= rough && (!whole || Number.isInteger(s))) ?? 1;
  const count = Math.max(1, Math.ceil(top / step - 1e-9));
  return Array.from({ length: count + 1 }, (_, k) => k * step);
}

/** Round ticks for the horizontal axis, from `from` to `to`, about `count` of them. */
export function marks(from: number, to: number, count: number): number[] {
  const step = axis(to - from, true)[1]! * (count < 4 ? 2 : 1);
  const out: number[] = [];
  for (let t = Math.ceil(from / step) * step; t <= to; t += step) out.push(t);
  return out;
}

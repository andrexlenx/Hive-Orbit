// What the report of a simulation says, from what the server has measured.

import type { Report } from "./protocol.ts";
import { QUEUE_ROWS } from "./stats.ts";

export interface StationSeries {
  name: string;
  since: number; // the first tick at which it was there
  queue: number[]; // mean length of the last 200 ticks
  columns: Record<string, number[]>; // one value for each measure of the simulation: 0 before it was founded
}

export function stationSeries({ measures, stations }: Report): StationSeries[] {
  const ticks = measures.tick, place = new Map(ticks.map((tick, k) => [tick, k])), found = new Map<string, StationSeries>();
  const columns = Object.keys(stations).filter((c) => c !== "tick" && c !== "station");
  stations["station"]?.forEach((station, row) => {
    const name = String(station), tick = Number(stations["tick"]![row]), k = place.get(tick);
    if (k === undefined) return;
    let s = found.get(name);
    if (!s) found.set(name, s = { name, since: tick, queue: [], columns: Object.fromEntries(columns.map((c) => [c, ticks.map(() => 0)])) });
    for (const c of columns) s.columns[c]![k] = Number(stations[c]![row]);
  });
  for (const s of found.values()) {
    const waited = s.columns["waited"] ?? [];
    s.queue = waited.map((w, k) => {
      const before = Math.max(0, k - QUEUE_ROWS), passed = ticks[k]! - ticks[before]!;
      return passed > 0 ? (w - waited[before]!) / passed : 0;
    });
  }
  return [...found.values()];
}

export interface Summary { name: string; first: number; last: number; least: number; most: number; mean: number }

/** Of each measure but the ticks. */
export function summaries({ measures }: Report): Summary[] {
  return Object.entries(measures).filter(([name, values]) => name !== "tick" && values.length > 0).map(([name, values]) => ({
    name, first: values[0]!, last: values.at(-1)!, mean: values.reduce((a, b) => a + b, 0) / values.length,
    least: values.reduce((a, b) => Math.min(a, b)), most: values.reduce((a, b) => Math.max(a, b)),
  }));
}

/** A table by columns, as a spreadsheet reads it. */
export function csv(table: Record<string, (number | string)[]>): string {
  const names = Object.keys(table), rows = table[names[0]!]?.length ?? 0;
  const cell = (x: number | string) => (typeof x === "string" && /[",\n\r]/.test(x) ? `"${x.replaceAll('"', '""')}"` : String(x));
  return [names, ...Array.from({ length: rows }, (_, k) => names.map((n) => table[n]![k]!))].map((row) => row.map(cell).join(",")).join("\r\n") + "\r\n";
}

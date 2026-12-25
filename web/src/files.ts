// What goes through files: the simulation under way, and its statistics.

import type { ErrorCode, Report } from "./protocol.ts";
import { fileName } from "./setup.ts";

export const SESSION_FILE = ".hive";
const SESSION_TYPE = "application/zip"; // the server accepts no other

/** Why the server has refused. */
export class Refused extends Error {
  readonly code: ErrorCode;
  constructor(code: ErrorCode) {
    super(code);
    this.code = code;
  }
}

async function ask(path: string, options?: RequestInit): Promise<Response> {
  const answer = await fetch(path, options).catch(() => { throw new Refused("no_answer"); });
  if (answer.ok) return answer;
  const { code } = await answer.json().catch(() => ({})) as { code?: ErrorCode };
  throw new Refused(code ?? "no_answer");
}

export function download(content: BlobPart, type: string, name: string): void {
  const url = URL.createObjectURL(new Blob([content], { type }));
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000); // the browser may not have read it yet
}

/** `large-swarm-tick-12000.hive` */
export const atTick = (name: string, tick: number | string, extension: string): string => fileName(`${name} tick ${tick}`, extension);

export async function saveSimulation(name: string): Promise<void> {
  const answer = await ask("/session");
  download(await answer.blob(), SESSION_TYPE, atTick(name, answer.headers.get("X-Tick") ?? "", SESSION_FILE.slice(1)));
}

/** The server then sends the new simulation to all the pages. */
export async function loadSimulation(file: File): Promise<void> {
  await ask("/session", { method: "POST", headers: { "Content-Type": SESSION_TYPE }, body: file });
}

export async function readReport(): Promise<Report> {
  return await (await ask("/statistics")).json() as Report;
}

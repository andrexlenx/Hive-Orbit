// To add a language: create <code>.ts exporting a `Messages` object and list it here.
// The language menu appears by itself once there are two.

import { en, type Messages } from "./en.ts";

export const locales: Record<string, Messages> = { en };
const FALLBACK = "en";
const STORAGE_KEY = "hive-orbit.locale";

export interface I18n {
  locale: string;
  t: Messages;
  number: (x: number, digits?: number) => string;
  percent: (x: number) => string;
  bodyName: (name: string) => string;
  shipName: (hull: string, id: number) => string;
  /** Of an agent, from the name it uses in the messages: "miner-3", or the name of a station. */
  agentName: (agent: string) => string;
}

export function createI18n(locale: string): I18n {
  const code = Object.hasOwn(locales, locale) ? locale : FALLBACK;
  const t = locales[code]!;
  const bodyName = (name: string) => t.bodyNames[name] ?? name;
  const shipName = (hull: string, id: number) => t.shipName(t.hulls[hull] ?? hull, id + 1);
  return {
    locale: code,
    t,
    number: (x, digits = 0) => x.toLocaleString(code, {
      minimumFractionDigits: digits, maximumFractionDigits: digits, useGrouping: "always",
    }),
    percent: (x) => x.toLocaleString(code, { style: "percent" }),
    bodyName,
    shipName,
    agentName: (agent) => {
      const [, hull, number] = /^(.+)-(\d+)$/.exec(agent) ?? [];
      return hull && Object.hasOwn(t.hulls, hull) ? shipName(hull, Number(number) - 1) : bodyName(agent);
    },
  };
}

/** The saved language, or the first one of the browser that is available. */
export function initialLocale(): string {
  const wanted = [localStorage.getItem(STORAGE_KEY), ...navigator.languages.map((l) => l.split("-")[0]!)];
  return wanted.find((l) => l !== null && Object.hasOwn(locales, l)) ?? FALLBACK;
}

export function saveLocale(locale: string): void {
  localStorage.setItem(STORAGE_KEY, locale);
}

// To add a language: create <code>.ts exporting a `Messages` object and list it here.
// The language menu appears by itself once there are two.

import { createContext, useContext } from "react";
import { en, type Messages } from "./en.ts";

export const locales: Record<string, Messages> = { en };
const FALLBACK = "en";
const STORAGE_KEY = "hive-orbit.locale";

export interface I18n {
  locale: string;
  t: Messages;
  number: (x: number, digits?: number) => string;
  /** With as many digits as it needs. */
  exact: (x: number) => string;
  percent: (x: number) => string;
  /** Of a simulation or a scenario: without a name of its own, it has the one of its world. */
  setupName: (setup: { name: string; world: string }) => string;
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
    exact: (x) => x.toLocaleString(code, { maximumSignificantDigits: 6 }),
    percent: (x) => x.toLocaleString(code, { style: "percent" }),
    setupName: ({ name, world }) => name || (t.worlds[world]?.name ?? world),
    bodyName,
    shipName,
    agentName: (agent) => {
      const [, hull, number] = /^(.+)-(\d+)$/.exec(agent) ?? [];
      return hull && Object.hasOwn(t.hulls, hull) ? shipName(hull, Number(number) - 1) : bodyName(agent);
    },
  };
}

export const I18nContext = createContext<I18n>(createI18n(FALLBACK));
export const useI18n = (): I18n => useContext(I18nContext);

/** The saved language, or the first one of the browser that is available. */
export function initialLocale(): string {
  const wanted = [localStorage.getItem(STORAGE_KEY), ...navigator.languages.map((l) => l.split("-")[0]!)];
  return wanted.find((l) => l !== null && Object.hasOwn(locales, l)) ?? FALLBACK;
}

export function saveLocale(locale: string): void {
  localStorage.setItem(STORAGE_KEY, locale);
}

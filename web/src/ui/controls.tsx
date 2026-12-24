// Small controls that more than one page uses.

import { useEffect, useState, type ReactNode } from "react";
import { locales, saveLocale, useI18n } from "../i18n/index.ts";
import { clamp, type Range } from "../setup.ts";

/** A choice among a few values, as buttons in a row. */
export function Choice<T extends string | number | null>({ label, options, value, onChange }: {
  label: string; options: { value: T; label: ReactNode }[]; value: T; onChange: (value: T) => void;
}) {
  return (
    <div role="group" aria-label={label} className="choice">
      {options.map((o) => <button key={o.value} aria-pressed={o.value === value} onClick={() => onChange(o.value)}>{o.label}</button>)}
    </div>
  );
}

/** A number that can be written freely: it reaches the range when the person leaves the field. */
export function NumberField({ id, label, value, range, whole = true, onChange }: {
  id?: string; label?: string; value: number; range: Range; whole?: boolean; onChange: (value: number) => void;
}) {
  const [text, setText] = useState<string | null>(null); // while it is being written
  const read = (s: string) => (whole ? Math.round(Number(s)) : Number(s));
  const good = (s: string) => s.trim() !== "" && read(s) === clamp(read(s), range);
  const leave = () => {
    if (text !== null && text.trim() !== "" && !Number.isNaN(read(text))) onChange(clamp(read(text), range));
    setText(null);
  };
  return (
    <input id={id} aria-label={label} type="number" min={range.min} max={range.max} step={whole ? 1 : "any"} value={text ?? value}
      onChange={(e) => { setText(e.target.value); if (good(e.target.value)) onChange(read(e.target.value)); }}
      onBlur={leave} onKeyDown={(e) => { if (e.key === "Enter") leave(); }} />
  );
}

/** Appears by itself once there are two languages. */
export function LanguageMenu({ onChange }: { onChange: (locale: string) => void }) {
  const { t, locale } = useI18n();
  if (Object.keys(locales).length < 2) return null;
  return (
    <label className="language">
      {t.languageLabel}
      <select value={locale} onChange={(e) => { saveLocale(e.target.value); onChange(e.target.value); }}>
        {Object.entries(locales).map(([code, m]) => <option key={code} value={code}>{m.language}</option>)}
      </select>
    </label>
  );
}

/** Close a menu when the person clicks elsewhere or presses Escape. */
export function useDismiss(open: boolean, inside: React.RefObject<HTMLElement | null>, close: () => void): void {
  useEffect(() => {
    if (!open) return;
    const listeners = new AbortController(), options = { signal: listeners.signal };
    document.addEventListener("pointerdown", (e) => { if (!inside.current?.contains(e.target as Node)) close(); }, options);
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); }, options);
    return () => listeners.abort();
  });
}

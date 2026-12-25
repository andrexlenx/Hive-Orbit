// What the tabs of the setup page have in common.

import { useEffect, useState } from "react";
import { picture } from "../../art.ts";
import { useI18n, type I18n } from "../../i18n/index.ts";
import { isShare, parameter, rangeOf, same, settingOf, type Range } from "../../parameters.ts";
import type { Parameter, Setting, Setup, WorldInfo } from "../../protocol.ts";
import { NumberField } from "../controls.tsx";
import { FleetIcon, type Group } from "../icons.tsx";

/** The scenario being written, and how to change it. */
export interface Editor {
  world: WorldInfo;
  setup: Setup;
  change: (changes: Partial<Setup>) => void;
  set: (changes: Record<string, Setting>) => void; // parameters, by path
}

export const unitOf = (t: I18n["t"], p: Parameter): string => (p.kind === "switch" ? "" : isShare(p) ? "%" : t.parameters.units[p.unit] ?? p.unit);

/** A value as people read it, with its unit. */
export function written({ t, exact }: I18n, p: Parameter, value: Setting): string {
  if (typeof value === "boolean") return value ? t.setup.advanced.on : t.setup.advanced.off;
  const unit = unitOf(t, p), text = [value].flat().map((x) => exact(isShare(p) ? x * 100 : x)).join(", ");
  return unit === "%" ? `${text}%` : `${text} ${unit}`.trim();
}

/** The field of a number, with its unit. `index`: which one, where a parameter holds more than one. */
export function ParameterField({ edit: { world, setup, set }, path, index, id, label }: { edit: Editor; path: string; index?: number; id?: string; label?: string }) {
  const { t } = useI18n(), p = parameter(world, path), unit = unitOf(t, p);
  if (p.kind === "switch") return null;
  const value = settingOf(world, setup.settings, path), one = (from: Setting) => (index === undefined ? from : (from as number[])[index]) as number;
  return (
    <span className={`quantity${same(one(value), one(p.value)) ? "" : " changed"}${unit.length > 6 ? " long" : ""}`}>
      <NumberField id={id} label={label} value={one(value)} range={rangeOf(world, setup, path)} whole={p.whole} factor={isShare(p) ? 100 : 1}
        onChange={(x) => set({ [path]: index === undefined ? x : (value as number[]).map((old, k) => (k === index ? x : old)) })} />
      {unit && <span>{unit}</span>}
    </span>
  );
}

export function Stepper({ group, id, label, note, value, range, onChange }: {
  group?: Group; id: string; label: string; note: string; value: number; range: Range; onChange: (value: number) => void;
}) {
  const { t } = useI18n();
  return (
    <div className="stepper">
      {group && <FleetIcon group={group} size={24} />}
      <div><label htmlFor={id}>{label}</label><small>{note}</small></div>
      <button aria-label={t.setup.fewer(label)} disabled={value <= range.min} onClick={() => onChange(value - 1)}>−</button>
      <NumberField id={id} value={value} range={range} onChange={onChange} />
      <button aria-label={t.setup.more(label)} disabled={value >= range.max} onClick={() => onChange(value + 1)}>+</button>
    </div>
  );
}

/** A number that is written or chosen on a line. */
export function Slider({ id, label, fieldLabel, value, range, least, most, onChange }: {
  id: string; label: string; fieldLabel: string; value: number; range: Range; least: string; most: string; onChange: (value: number) => void;
}) {
  return (
    <div className="slider">
      <div><label htmlFor={id}>{label}</label><NumberField label={fieldLabel} value={value} range={range} onChange={onChange} /></div>
      <input id={id} type="range" {...range} value={value} onChange={(e) => onChange(Number(e.target.value))} />
      <div className="muted small"><span>{least}</span><span>{most}</span></div>
    </div>
  );
}

/** A drawing, without its sky. */
export function Picture({ file, alt, dim }: { file: string; alt: string; dim?: boolean }) {
  const [source, setSource] = useState<string>();
  useEffect(() => {
    let here = true;
    picture(file).then((url) => { if (here) setSource(url); }, () => { /* the page works without it */ });
    return () => { here = false; };
  }, [file]);
  return <img src={source} alt={alt} className={dim ? "dim" : undefined} />;
}

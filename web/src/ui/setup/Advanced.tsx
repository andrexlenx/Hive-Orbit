// The last tab: all the other parameters, by subject.

import { Fragment, useState } from "react";
import { CATALOG, pathsOf, type Section } from "../../catalog.ts";
import { useI18n, type I18n } from "../../i18n/index.ts";
import { isShare, parameter, settingOf, tabOf } from "../../parameters.ts";
import type { Parameter, Setting } from "../../protocol.ts";
import { Switch } from "../controls.tsx";
import { UndoIcon } from "../icons.tsx";
import { ParameterField, unitOf, type Editor } from "./fields.tsx";

const COUNT = CATALOG.flatMap((c) => c.sections.flatMap(pathsOf)).length;

/** A value as people read it, with its unit. */
function written({ t, exact }: I18n, p: Parameter, value: Setting): string {
  if (typeof value === "boolean") return value ? t.setup.advanced.on : t.setup.advanced.off;
  const unit = unitOf(t, p), text = [value].flat().map((x) => exact(isShare(p) ? x * 100 : x)).join(", ");
  return unit === "%" ? `${text}%` : `${text} ${unit}`.trim();
}

export function Advanced({ edit }: { edit: Editor }) {
  const i18n = useI18n(), { t, number } = i18n, s = t.setup.advanced, names = t.parameters;
  const { setup, change } = edit;
  const [open, setOpen] = useState(CATALOG[0]!.id);
  const [query, setQuery] = useState("");
  const [only, setOnly] = useState(false);
  const isChanged = (path: string) => path in setup.settings;
  const words = query.trim().toLowerCase(), everywhere = only || words !== "";
  const wanted = (path: string, ...text: (string | undefined)[]) =>
    (!only || isChanged(path)) && (!words || [path, ...text].join(" ").toLowerCase().includes(words));

  /** Without what the search and the switch leave out. */
  const filtered = (section: Section, title: string): Section => (!everywhere ? section : "paths" in section
    ? { ...section, paths: section.paths.filter((p) => wanted(p, title, ...(names.names[p] ?? []))) }
    : { ...section, rows: Object.fromEntries(Object.entries(section.rows).filter(([row, paths]) =>
      paths.some((p, k) => p && wanted(p, title, names.rows[row], names.columns[section.columns[k]!])))) });
  const sections = CATALOG.filter((c) => everywhere || c.id === open).flatMap((c) => c.sections.map((x) => {
    const title = names.sections[x.id] ?? x.id, category = names.categories[c.id] ?? c.id;
    return { key: `${c.id} ${x.id}`, title: everywhere ? `${category}: ${title.toLowerCase()}` : title, section: filtered(x, title) };
  })).filter(({ section }) => pathsOf(section).length);

  return (
    <div className="advanced">
      <nav aria-label={s.list}>
        {CATALOG.map((c, k) => {
          const changed = c.sections.flatMap(pathsOf).filter(isChanged).length;
          return (
            <Fragment key={c.id}>
              {c.group !== CATALOG[k - 1]?.group && <small className="muted">{names.groups[c.group]}</small>}
              <button className="quiet" aria-pressed={!everywhere && c.id === open} onClick={() => { setOpen(c.id); setQuery(""); setOnly(false); }}>
                <span>{names.categories[c.id] ?? c.id}</span>
                {changed > 0 && <span className="badge" aria-label={t.setup.changed(number(changed))}>{number(changed)}</span>}
              </button>
            </Fragment>
          );
        })}
      </nav>
      <div className="found">
        <div className="filters">
          <input aria-label={s.search} placeholder={s.searchHint(number(COUNT))} value={query} onChange={(e) => setQuery(e.target.value)} />
          <label><Switch checked={only} onChange={setOnly} />{s.only}</label>
          <button disabled={!Object.keys(setup.settings).some((p) => tabOf(p) === "advanced")}
            onClick={() => change({ settings: Object.fromEntries(Object.entries(setup.settings).filter(([p]) => tabOf(p) !== "advanced")) })}>{s.reset}</button>
        </div>
        {sections.length === 0 && <p className="muted" role="status">{words ? s.noMatch : s.noChange}</p>}
        {sections.map(({ key, title, section }) => (
          <section key={key}>
            <h3>{title}</h3>
            {"paths" in section
              ? <div className="rows">{section.paths.map((path) => <Row key={path} edit={edit} path={path} />)}</div>
              : <Table edit={edit} {...section} />}
          </section>
        ))}
      </div>
    </div>
  );
}

function Row({ edit, path }: { edit: Editor; path: string }) {
  const { t, number } = useI18n(), p = parameter(edit.world, path), [name, note] = t.parameters.names[path] ?? [path, ""];
  const value = settingOf(edit.world, edit.setup.settings, path);
  return (
    <div className="row" title={path}>
      <div><label htmlFor={path}>{name}</label><small className="muted">{note}</small><Undo edit={edit} path={path} name={name} /></div>
      {p.kind === "switch" ? <Switch id={path} checked={value === true} onChange={(on) => edit.set({ [path]: on })} />
        : p.kind === "number" ? <ParameterField edit={edit} path={path} id={path} />
          : (
            <div className="several">
              {p.value.map((_, k) => <ParameterField key={k} edit={edit} path={path} index={k} id={k ? undefined : path} label={k ? `${name}, ${number(k + 1)}` : undefined} />)}
            </div>
          )}
    </div>
  );
}

function Table({ edit, columns, rows }: { edit: Editor; columns: string[]; rows: Record<string, (string | null)[]> }) {
  const { t } = useI18n(), { parameters: names } = t;
  return (
    <div className="scroll">
      <table>
        <thead><tr><td />{columns.map((c) => <th key={c} scope="col">{names.columns[c] ?? c}</th>)}</tr></thead>
        <tbody>
          {Object.entries(rows).map(([row, paths]) => (
            <tr key={row}>
              <th scope="row">{names.rows[row] ?? row}</th>
              {paths.map((path, k) => {
                const name = `${names.rows[row] ?? row}, ${(names.columns[columns[k]!] ?? "").toLowerCase()}`;
                return <td key={k} title={path ?? undefined}>{path && <div><ParameterField edit={edit} path={path} label={name} /><Undo edit={edit} path={path} name={name} small /></div>}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Back to the value of the world, if it is another one. */
function Undo({ edit, path, name, small = false }: { edit: Editor; path: string; name: string; small?: boolean }) {
  const i18n = useI18n(), s = i18n.t.setup.advanced;
  if (!(path in edit.setup.settings)) return null;
  const p = parameter(edit.world, path), value = written(i18n, p, p.value), label = s.backOf(name, value);
  return (
    <button className={small ? "quiet undo square" : "quiet undo"} aria-label={label} title={small ? label : undefined} onClick={() => edit.set({ [path]: p.value })}>
      <UndoIcon />{!small && s.back(value)}
    </button>
  );
}

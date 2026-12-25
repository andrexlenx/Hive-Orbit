// The page before the simulation: its initial parameters, and the scenarios that hold them.

import { useRef, useState, type ComponentType, type ReactNode } from "react";
import { useI18n } from "../../i18n/index.ts";
import logo from "../../logo.svg";
import type { Command, Setup, SetupPage as Page } from "../../protocol.ts";
import { TABS, changeSettings, type Tab } from "../../parameters.ts";
import { LONGEST_NAME, changesOf, fileName, fit, readSetup, sameSetup, writeSetup } from "../../setup.ts";
import { LanguageMenu } from "../controls.tsx";
import { CrossIcon } from "../icons.tsx";
import { Advanced } from "./Advanced.tsx";
import { Asteroids } from "./Asteroids.tsx";
import type { Editor } from "./fields.tsx";
import { General } from "./General.tsx";
import { Preview } from "./Preview.tsx";
import { Stations } from "./Stations.tsx";

const PAGES: Record<Tab, ComponentType<{ edit: Editor }>> = { general: General, stations: Stations, asteroids: Asteroids, advanced: Advanced };

export function SetupPage({ page, starting, notice, send, onLanguage }: {
  page: Page; starting: boolean; notice: ReactNode; send: (c: Command) => void; onLanguage: (locale: string) => void;
}) {
  const { t, number, setupName } = useI18n();
  const s = t.setup;
  const [setup, setSetup] = useState<Setup>(() => ({ ...page.setup, name: setupName(page.setup) }));
  /** The scenario that the parameters come from: a world, or a saved one by its name, which is unique. */
  const [origin, setOrigin] = useState(() => (page.saves.some((x) => sameSetup(x.setup, page.setup)) ? `save ${page.setup.name}` : page.setup.world));
  const [deleting, setDeleting] = useState<string | null>(null);
  const [badFile, setBadFile] = useState(false);
  const file = useRef<HTMLInputElement>(null);
  const world = page.worlds.find((w) => w.defaults.world === setup.world)!;
  const [tab, setTab] = useState<Tab>("general");
  const edit: Editor = {
    world, setup,
    change: (c) => setSetup(fit(world, { ...setup, ...c })),
    set: (changes) => setSetup(fit(world, { ...setup, settings: changeSettings(world, setup.settings, changes) })),
  };
  const changes = changesOf(world, setup), count = Object.values(changes).flat().length, Fields = PAGES[tab], worldName = setupName(world.defaults);
  const open = (chosen: Setup, from: string) => {
    setSetup({ ...chosen, name: setupName(chosen) });
    setOrigin(from);
    setBadFile(false);
  };
  const named = { ...setup, name: setup.name.trim() || setupName({ name: "", world: setup.world }) };
  const saved = page.saves.find((x) => x.setup.name === named.name);
  const upToDate = !!saved && sameSetup(saved.setup, named);

  const load = async (f: File | undefined) => {
    const read = f && readSetup(await f.text(), page.worlds);
    if (read) open(read, "file");
    else setBadFile(!!f);
  };
  const download = () => {
    const url = URL.createObjectURL(new Blob([writeSetup(named)], { type: "application/json" }));
    Object.assign(document.createElement("a"), { href: url, download: fileName(named.name) }).click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="setup">
      <header>
        <img src={logo} alt="" width="52" height="52" />
        <div><h1>{t.title}</h1><p className="muted">{s.intro}</p></div>
        <LanguageMenu onChange={onLanguage} />
      </header>
      <main>
        <section className="card scenarios">
          <h2>{s.scenarios}</h2>
          <ul>
            {page.worlds.map(({ defaults: d }) => (
              <li key={d.world}>
                <button className="scenario" aria-pressed={origin === d.world} onClick={() => open(d, d.world)}>
                  <span>{setupName(d)}</span><small>{t.worlds[d.world]?.note}</small>
                </button>
              </li>
            ))}
            {page.saves.map(({ id, setup: x }) => (
              <li key={id}>
                <button className="scenario" aria-pressed={origin === `save ${x.name}`} onClick={() => open(x, `save ${x.name}`)}>
                  <span>{x.name}</span><small>{s.savedNote(setupName({ name: "", world: x.world }), number(x.stations), x.stations === 1)}</small>
                </button>
                {deleting === id ? (
                  <div className="confirm" role="group" aria-label={s.confirmDelete}>
                    <span>{s.confirmDelete}</span>
                    <button onClick={() => { send({ command: "delete", id }); setDeleting(null); }}>{s.yes}</button>
                    <button onClick={() => setDeleting(null)}>{s.no}</button>
                  </div>
                ) : <button className="quiet delete" aria-label={s.delete(x.name)} title={s.delete(x.name)} onClick={() => setDeleting(id)}><CrossIcon /></button>}
              </li>
            ))}
          </ul>
          <div className="load">
            {badFile && <p className="warning" role="alert">{s.notAScenario}</p>}
            <button onClick={() => file.current?.click()}>{s.load}</button>
            <input ref={file} type="file" accept=".json,application/json" hidden
              onChange={(e) => { void load(e.target.files?.[0]); e.target.value = ""; }} />
          </div>
        </section>
        <section className="card parameters">
          <nav aria-label={s.tabList}>
            {TABS.map((k) => (
              <button key={k} className="quiet" aria-current={k === tab ? "page" : undefined} onClick={() => setTab(k)}>
                {s.tabs[k]}{changes[k].length > 0 && <span className="badge" aria-label={s.changed(number(changes[k].length))}>{number(changes[k].length)}</span>}
              </button>
            ))}
          </nav>
          <Fields edit={edit} />
        </section>
        {tab !== "advanced" && <Preview world={world} setup={setup} tab={tab} />}
      </main>
      <footer>
        <label htmlFor="name">{s.name}</label>
        <input id="name" value={setup.name} maxLength={LONGEST_NAME} onChange={(e) => setSetup({ ...setup, name: e.target.value })} />
        <button disabled={upToDate} onClick={() => { send({ command: "save", setup: named }); setOrigin(`save ${named.name}`); }}>
          {upToDate ? s.saved : saved ? s.replace : s.save}
        </button>
        <button onClick={download}>{s.export}</button>
        <div className="changes">
          <span>{count ? s.changes(number(count), count === 1, worldName) : s.noChanges(worldName)}</span>
          {count > 0 && <button className="quiet" onClick={() => setSetup({ ...world.defaults, name: setup.name })}>{s.resetAll}</button>}
        </div>
        <div className="notice" role="status">{notice}</div>
        <button className="primary" data-sound="none" disabled={starting} onClick={() => send({ command: "start", setup: named })}>{starting ? s.starting : s.start}</button>
      </footer>
    </div>
  );
}

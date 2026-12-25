// The page before the simulation: its initial parameters, and the scenarios that hold them.

import { useRef, useState, type ReactNode } from "react";
import { useI18n } from "../i18n/index.ts";
import logo from "../logo.svg";
import type { Command, Setup, SetupPage as Page } from "../protocol.ts";
import { LONGEST_NAME, WORLD_SCALES, fileName, fit, limits, readSetup, sameSetup, writeSetup, type Range } from "../setup.ts";
import { Choice, LanguageMenu, NumberField } from "./controls.tsx";
import { CrossIcon, FleetIcon, type Group } from "./icons.tsx";
import { CloseUp, WorldMap } from "./Preview.tsx";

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
  const range = limits(world, setup);
  const change = (c: Partial<Setup>) => setSetup(fit(world, { ...setup, ...c }));
  const open = (chosen: Setup, from: string) => {
    setSetup({ ...chosen, name: setupName(chosen) });
    setOrigin(from);
    setBadFile(false);
  };
  const named = { ...setup, name: setup.name.trim() || setupName({ name: "", world: setup.world }) };
  const saved = page.saves.find((x) => x.setup.name === named.name);
  const upToDate = !!saved && sameSetup(saved.setup, named);
  const scales = [...new Set([...WORLD_SCALES.filter((k) => k > world.minWorldScale), world.minWorldScale, world.defaults.worldScale, setup.worldScale])]
    .filter((k) => k >= 1).sort((a, b) => a - b);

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
          <div className="fleet-parameters">
            <h2>{s.fleet}</h2>
            <Stepper group="station" label={s.stations} note={s.stationsNote(number(range.stations.max))} value={setup.stations} range={range.stations}
              onChange={(stations) => change({ stations })} />
            <Stepper group="miner" label={s.miners} note={s.minersNote} value={setup.ships.miner} range={range.miner}
              onChange={(miner) => change({ ships: { ...setup.ships, miner } })} />
            <Stepper group="hauler" label={s.haulers} note={s.haulersNote} value={setup.ships.hauler} range={range.hauler}
              onChange={(hauler) => change({ ships: { ...setup.ships, hauler } })} />
            {range.hauler.max === setup.ships.hauler && <p className="muted small">{s.room(number(world.shipsPerStation * setup.stations))}</p>}
          </div>
          <div>
            <h2>{s.resources}</h2>
            <div className="stock">
              {([["metal", t.metal], ["silicate", t.silicate], ["energy", s.energy]] as const).map(([k, label]) => (
                <label key={k}>{label}<NumberField whole={false} value={setup.stock[k]} range={range.stock} onChange={(x) => change({ stock: { ...setup.stock, [k]: x } })} /></label>
              ))}
            </div>
          </div>
          <div>
            <h2>{s.world}</h2>
            <div className="world">
              <div className="field">
                <span>{s.worldScale}</span>
                <Choice label={s.worldScale} value={setup.worldScale} onChange={(worldScale) => change({ worldScale })}
                  options={scales.map((k) => ({ value: k, label: `${number(k, Number.isInteger(k) ? 0 : 1)}×` }))} />
              </div>
              <div className="field">
                <label htmlFor="seed">{s.seed}</label>
                <div className="seed">
                  <NumberField id="seed" value={setup.seed} range={range.seed} onChange={(seed) => change({ seed })} />
                  <button onClick={() => change({ seed: Math.floor(Math.random() * range.seed.max) })}>{s.random}</button>
                </div>
              </div>
            </div>
            <div className="slots">
              <div>
                <label htmlFor="slots">{s.slots}</label>
                <NumberField label={s.slotCount} value={setup.slots} range={range.slots} onChange={(slots) => change({ slots })} />
              </div>
              <input id="slots" type="range" {...range.slots} value={setup.slots} onChange={(e) => change({ slots: Number(e.target.value) })} />
              <div className="muted small"><span>{number(range.slots.min)}</span><span>{s.sideBySide(number(range.slots.max))}</span></div>
            </div>
          </div>
        </section>
        <section className="card preview">
          <h2>{s.preview}</h2>
          <WorldMap world={world} stations={setup.stations} slots={setup.slots} />
          <CloseUp world={world} setup={setup} />
        </section>
      </main>
      <footer>
        <label htmlFor="name">{s.name}</label>
        <input id="name" value={setup.name} maxLength={LONGEST_NAME} onChange={(e) => setSetup({ ...setup, name: e.target.value })} />
        <button disabled={upToDate} onClick={() => { send({ command: "save", setup: named }); setOrigin(`save ${named.name}`); }}>
          {upToDate ? s.saved : saved ? s.replace : s.save}
        </button>
        <button onClick={download}>{s.export}</button>
        <div className="notice" role="status">{notice}</div>
        <button className="primary" data-sound="none" disabled={starting} onClick={() => send({ command: "start", setup: named })}>{starting ? s.starting : s.start}</button>
      </footer>
    </div>
  );
}

function Stepper({ group, label, note, value, range, onChange }: {
  group: Group; label: string; note: string; value: number; range: Range; onChange: (value: number) => void;
}) {
  const { t } = useI18n(), id = `${group}-count`;
  return (
    <div className="stepper">
      <FleetIcon group={group} size={24} />
      <div><label htmlFor={id}>{label}</label><small>{note}</small></div>
      <button aria-label={t.setup.fewer(label)} disabled={value <= range.min} onClick={() => onChange(value - 1)}>−</button>
      <NumberField id={id} value={value} range={range} onChange={onChange} />
      <button aria-label={t.setup.more(label)} disabled={value >= range.max} onClick={() => onChange(value + 1)}>+</button>
    </div>
  );
}

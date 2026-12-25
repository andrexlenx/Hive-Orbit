// The second tab: how many stations there are, how far they can grow, and whether they found others.

import { useI18n } from "../../i18n/index.ts";
import { numberOf, rangeOf, settingOf } from "../../parameters.ts";
import { limits } from "../../setup.ts";
import { Switch } from "../controls.tsx";
import { FleetIcon } from "../icons.tsx";
import { Picture, Stepper, type Editor } from "./fields.tsx";

/** The same as `LEVELS` in hive_orbit/physics/places/docking.py. */
const LEVELS = [
  { level: 1, file: "MegaStation", terminals: 2, bays: 1 },
  { level: 2, file: "MegaStation2", terminals: 4, bays: 2 },
  { level: 3, file: "MegaStation3", terminals: 6, bays: 4 },
];
const FIRST = "stations.first_level", LAST = "stations.last_level", FOUNDING = "stations.founding", MOST = "stations.most_stations";

export function Stations({ edit }: { edit: Editor }) {
  const { t, number, percent } = useI18n(), s = t.setup, { world, setup, change, set } = edit, { settings } = setup;
  const first = numberOf(world, settings, FIRST), last = numberOf(world, settings, LAST), founding = settingOf(world, settings, FOUNDING) === true;
  const yields = settingOf(world, settings, "stations.yields") as number[], most = limits(world, setup).stations;
  // as `Founding.stimulus` in hive_orbit/agents/stations/founding.py
  const when = last === 1 ? s.founding.queue : first === last ? s.founding.busy : s.founding.highest;
  return (
    <>
      <section>
        <h2>{s.atStart}</h2>
        <Stepper group="station" id="stations" label={s.stations} note={s.stationsNote(number(most.max))} value={setup.stations} range={most}
          onChange={(stations) => change({ stations })} />
      </section>
      <section>
        <h2>{s.levels.title}</h2>
        <div className="levels">
          <div />
          {LEVELS.map(({ level, file, terminals, bays }) => (
            <div key={level} className="level-picture">
              <Picture file={file} alt={s.levels.picture(number(level))} dim={level < first || level > last} />
              <span>{s.levels.harbor(number(terminals), number(bays), bays === 1)}</span>
              <small className="muted">{s.levels.yields(percent(yields[level - 1]!))}</small>
            </div>
          ))}
          {([[FIRST, first, s.levels.first, s.levels.firstNote], [LAST, last, s.levels.last, s.levels.lastNote]] as const).map(([path, chosen, label, note]) => (
            <div key={path} role="group" aria-label={label} className="choice">
              <div>{label}<small className="muted">{note}</small></div>
              {LEVELS.map(({ level }) => (
                <button key={level} aria-pressed={level === chosen} disabled={path === LAST && level < first} onClick={() => set({ [path]: level })}>{s.levels.level(number(level))}</button>
              ))}
            </div>
          ))}
        </div>
        <p className="soft">{first === last ? s.levels.same(number(first)) : s.levels.upgrades(number(first), number(last))}</p>
      </section>
      <section>
        <h2>{s.founding.title}</h2>
        <div className="stepper">
          <FleetIcon group="founder" size={24} />
          <div><label htmlFor="founding">{s.founding.label}</label><small>{founding ? when : s.founding.off}</small></div>
          <Switch id="founding" checked={founding} onChange={(on) => set({ [FOUNDING]: on })} />
        </div>
        {founding && (
          <div className="inside">
            <Stepper id="most-stations" label={s.founding.most} note={s.founding.mostNote} value={numberOf(world, settings, MOST)} range={rangeOf(world, setup, MOST)}
              onChange={(x) => set({ [MOST]: x })} />
          </div>
        )}
      </section>
    </>
  );
}

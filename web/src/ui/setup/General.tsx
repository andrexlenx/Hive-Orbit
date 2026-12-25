// The first tab: ships, resources and world.

import { useI18n } from "../../i18n/index.ts";
import { SHARED_STOCK, settingOf } from "../../parameters.ts";
import { WORLD_SCALES, limits } from "../../setup.ts";
import { Choice, NumberField, Switch } from "../controls.tsx";
import { Slider, Stepper, type Editor } from "./fields.tsx";

export function General({ edit: { world, setup, change, set } }: { edit: Editor }) {
  const { t, number, exact } = useI18n(), s = t.setup, range = limits(world, setup), shared = settingOf(world, setup.settings, SHARED_STOCK) === true;
  const scales = [...new Set([...WORLD_SCALES.filter((k) => k > world.minWorldScale), world.minWorldScale, world.defaults.worldScale, setup.worldScale])]
    .filter((k) => k >= 1).sort((a, b) => a - b);
  return (
    <>
      <section>
        <h2>{s.fleet}</h2>
        <Stepper group="miner" id="miners" label={s.miners} note={s.minersNote} value={setup.ships.miner} range={range.miner}
          onChange={(miner) => change({ ships: { ...setup.ships, miner } })} />
        <Stepper group="hauler" id="haulers" label={s.haulers} note={s.haulersNote} value={setup.ships.hauler} range={range.hauler}
          onChange={(hauler) => change({ ships: { ...setup.ships, hauler } })} />
        {range.hauler.max === setup.ships.hauler && <p className="muted small">{s.room(number(world.shipsPerStation * setup.stations))}</p>}
      </section>
      <section>
        <h2>{s.resources}</h2>
        <p className="muted small">{shared ? s.resourcesShared : s.resourcesNote}</p>
        <div className="fields">
          {([["metal", t.metal], ["silicate", t.silicate], ["energy", s.energy]] as const).map(([k, label]) => (
            <label key={k} className="field">{label}<NumberField whole={false} value={setup.stock[k]} range={range.stock} onChange={(x) => change({ stock: { ...setup.stock, [k]: x } })} /></label>
          ))}
        </div>
        <div className="stepper">
          <div><label htmlFor="shared-stock">{s.share}</label><small>{s.shareNote}</small></div>
          <Switch id="shared-stock" checked={shared} onChange={(on) => set({ [SHARED_STOCK]: on })} />
        </div>
      </section>
      <section>
        <h2>{s.world}</h2>
        <div className="world">
          <div className="field">
            <span>{s.worldScale}</span>
            <Choice label={s.worldScale} value={setup.worldScale} onChange={(worldScale) => change({ worldScale })}
              options={scales.map((k) => ({ value: k, label: `${exact(k)}×` }))} />
          </div>
          <div className="field">
            <label htmlFor="seed">{s.seed}</label>
            <div className="seed">
              <NumberField id="seed" value={setup.seed} range={range.seed} onChange={(seed) => change({ seed })} />
              <button onClick={() => change({ seed: Math.floor(Math.random() * range.seed.max) })}>{s.random}</button>
            </div>
          </div>
        </div>
        <Slider id="slots" label={s.slots} fieldLabel={s.slotCount} value={setup.slots} range={range.slots}
          least={number(range.slots.min)} most={s.sideBySide(number(range.slots.max))} onChange={(slots) => change({ slots })} />
      </section>
    </>
  );
}

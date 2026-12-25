// The third tab: the belt and what it is made of.

import { useI18n } from "../../i18n/index.ts";
import { numberOf, rangeOf } from "../../parameters.ts";
import type { SpectralClass } from "../../protocol.ts";
import { ParameterField, Picture, Slider, type Editor } from "./fields.tsx";

export const CLASS_COLOR: Record<SpectralClass, string> = { C: "#7b8494", S: "#b58a63", M: "#a9b7c6" };
export const CLASSES = Object.keys(CLASS_COLOR) as SpectralClass[];
const DRAWINGS: Record<SpectralClass, string> = { C: "AsteroidCarbon", S: "AsteroidStony", M: "AsteroidMetallic" };

export function Asteroids({ edit }: { edit: Editor }) {
  const { t, number, percent } = useI18n(), s = t.setup.asteroids, { world, setup, set } = edit;
  const of = (path: string) => numberOf(world, setup.settings, path), many = rangeOf(world, setup, "asteroids.count");
  return (
    <>
      <section>
        <h2>{s.belt}</h2>
        <Slider id="asteroids" label={s.count} fieldLabel={s.count} value={of("asteroids.count")} range={many} least={number(many.min)} most={number(many.max)}
          onChange={(x) => set({ "asteroids.count": x })} />
        <div className="fields wide">
          {Object.entries(s.fields).map(([path, [name, note]]) => (
            <label key={path} className="field">{name}<ParameterField edit={edit} path={path} /><small>{note}</small></label>
          ))}
        </div>
      </section>
      <section>
        <h2>{s.composition}</h2>
        <div className="mix" role="img" aria-label={s.shares}>
          {CLASSES.map((c) => <div key={c} style={{ flexGrow: of(`asteroids.${c.toLowerCase()}.share`), background: CLASS_COLOR[c] }} />)}
        </div>
        <div className="scroll">
          <table className="composition">
            <thead><tr><th scope="col">{s.class}</th><th scope="col">{s.share}</th><th scope="col">{s.ore}</th><th scope="col">{s.grade}</th></tr></thead>
            <tbody>
              {CLASSES.map((c) => {
                const [name, note] = s.classes[c], path = `asteroids.${c.toLowerCase()}`, metal = of(`${path}.metal`);
                return (
                  <tr key={c}>
                    <th scope="row"><div className="class"><Picture file={DRAWINGS[c]} alt="" /><div>{name}<small className="muted">{note}</small></div></div></th>
                    <td><ParameterField edit={edit} path={`${path}.share`} label={s.shareOf(name)} /></td>
                    <td>
                      <div className="slider">
                        <input type="range" aria-label={s.metalOf(name)} min="0" max="100" value={Math.round(metal * 100)} onChange={(e) => set({ [`${path}.metal`]: Number(e.target.value) / 100 })} />
                        <div className="muted small"><span>{s.metal(percent(metal))}</span><span>{s.silicate(percent(1 - metal))}</span></div>
                      </div>
                    </td>
                    <td>
                      <div className="grades">
                        <ParameterField edit={edit} path={`${path}.poorest`} label={s.poorest(name)} /><span className="muted">{s.to}</span>
                        <ParameterField edit={edit} path={`${path}.richest`} label={s.richest(name)} />
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

// The Dyson ring, still: each slot has the colour of the station that built its collector.

import { memo, useMemo, useState, type PointerEvent } from "react";
import { useI18n } from "../i18n/index.ts";
import type { Init, RingState } from "../protocol.ts";
import { ringSlots, sector, slotAt, type Slot } from "../ring.ts";
import { NumberField } from "./controls.tsx";
import { STATION_COLOR, STATION_DARK, stationBodies } from "./stations.ts";

const INNER = 288, OUTER = 338, NUMBERS = 362; // radii, in a drawing 800 wide
const FREE = "#16233a";
const MANY = 240; // with more slots than these, a close up shows those around the chosen one
const CLOSE_UP = 41; // slots
const RAYS = Array.from({ length: 12 }, (_, k) => {
  const c = Math.cos((k * Math.PI) / 6), s = Math.sin((k * Math.PI) / 6);
  return `M${(52 * c).toFixed(1)} ${(52 * s).toFixed(1)}L${(66 * c).toFixed(1)} ${(66 * s).toFixed(1)}`;
}).join("");

const colorOf = ({ state, station }: Slot): string =>
  (state === "lit" ? STATION_COLOR[station] ?? "#7ff6ff" : state === "reserved" ? STATION_DARK[station] ?? "#2c4060" : FREE);

export const RingPage = memo(function RingPage({ init, ring, power }: { init: Init; ring: RingState; power: number }) {
  const { t, number, bodyName, shipName } = useI18n(), r = t.ringPage;
  const shared = init.setup.settings["ring.shared"] !== false; // or each station has what its own collectors gather
  const [chosen, setChosen] = useState(0);
  const [hovered, setHovered] = useState<number | null>(null);
  const [only, setOnly] = useState<number | null>(null);
  const stations = useMemo(() => stationBodies(init), [init]);
  const slots = useMemo(() => ringSlots(ring, stations), [ring, stations]);
  const count = slots.length, turn = (2 * Math.PI) / count, lit = slots.filter((s) => s.state === "lit").length;
  // one path for each colour: thousands of slots cost as much as a few
  const paths = useMemo(() => {
    const gap = Math.min(0.08 * turn, 0.004), byLook = new Map<string, { fill: string; station: number; d: string }>();
    slots.forEach((s, k) => {
      const fill = colorOf(s), look = `${fill} ${s.station}`, path = byLook.get(look) ?? { fill, station: s.station, d: "" };
      path.d += sector(INNER, OUTER, k * turn + gap, (k + 1) * turn - gap);
      byLook.set(look, path);
    });
    return [...byLook.values()];
  }, [slots, turn]);
  const each = Math.max(1, Math.round(count / 12 / 10)) * 10; // a number every so many slots
  const k = hovered ?? Math.min(chosen, count - 1), slot = slots[k]!;
  const under = (e: PointerEvent<SVGSVGElement>): number | null => {
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(e.currentTarget.getScreenCTM()!.inverse()), d = Math.hypot(p.x, p.y);
    return d > INNER - 12 && d < OUTER + 12 ? slotAt(p.x, p.y, count) : null;
  };
  const station = slot.station >= 0 ? bodyName(init.bodies[stations[slot.station]!]!.name) : "";
  const details: [string, string][] = slot.state === "lit"
    ? [[r.collector, shipName("collector", slot.ship)], [t.builtBy, station], [r.installedAt, number(slot.installed)]]
    : slot.state === "reserved" ? [[r.status, slot.ship >= 0 ? r.statusComing : r.statusReserved], [r.stations, station]] : [[r.status, r.statusFree]];
  return (
    <main className="page ring">
      <section className="card drawing">
        <svg role="img" aria-label={r.label(number(lit), number(count))} viewBox="-400 -400 800 800" className={hovered === null ? undefined : "pointing"}
          onPointerMove={(e) => setHovered(under(e))} onPointerLeave={() => setHovered(null)} onClick={() => { if (hovered !== null) setChosen(hovered); }}>
          <circle r="42" fill="#ffc23d" />
          <path d={RAYS} stroke="#ffc23d" strokeWidth="5" strokeLinecap="round" />
          {slots.map((_, j) => j).filter((j) => j % each === 0 && count - j >= each / 2).map((j) => (
            <text key={j} x={NUMBERS * Math.cos((j + 0.5) * turn)} y={-NUMBERS * Math.sin((j + 0.5) * turn) + 5} textAnchor="middle">{number(j + 1)}</text>
          ))}
          {paths.map((p) => <path key={`${p.fill} ${p.station}`} d={p.d} fill={p.fill} opacity={only === null || only === p.station ? 1 : 0.25} />)}
          <path d={sector(INNER - 3, OUTER + 3, k * turn, (k + 1) * turn)} fill="none" stroke="#ffffff" strokeWidth="3" />
        </svg>
        {count > MANY && (
          <div className="slice">
            <span className="muted">{r.closeUp}</span>
            <div>
              {Array.from({ length: CLOSE_UP }, (_, j) => (k + j - (CLOSE_UP - 1) / 2 + count) % count).map((j) => (
                <button key={j} aria-label={t.slotShort(number(j + 1))} title={t.slotShort(number(j + 1))} aria-pressed={j === k} style={{ background: colorOf(slots[j]!) }} onClick={() => setChosen(j)} />
              ))}
            </div>
          </div>
        )}
      </section>
      <aside>
        <section className="card">
          <h2>{t.ring}</h2>
          <p className="total"><b>{number(lit)}</b> {r.ofSlots(number(count))}</p>
          <dl><div><dt>{r.power}</dt><dd>{number(power, 3)}</dd></div><div><dt>{r.toEach}</dt><dd>{shared ? number(power / stations.length, 3) : r.own}</dd></div></dl>
        </section>
        <section className="card">
          <h3>{r.stations}</h3>
          {stations.map((b, i) => (
            <button key={b} className="quiet" aria-pressed={only === i} onClick={() => setOnly(only === i ? null : i)}>
              <span className="swatch" style={{ background: STATION_COLOR[i] }} /><span>{bodyName(init.bodies[b]!.name)}</span>
              <span>{number(slots.filter((s) => s.state === "lit" && s.station === i).length)}</span>
            </button>
          ))}
          <ul>
            <li><span className="swatch" style={{ background: STATION_COLOR[0] }} />{r.lit}</li>
            <li><span className="swatch" style={{ background: STATION_DARK[0] }} />{r.reserved}</li>
            <li><span className="swatch free" style={{ background: FREE }} />{r.free}</li>
          </ul>
        </section>
        <section className="card">
          <header><h3><label htmlFor="slot">{r.slot}</label></h3><NumberField id="slot" value={k + 1} range={{ min: 1, max: count }} onChange={(n) => setChosen(n - 1)} /></header>
          <dl>{details.map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>
        </section>
      </aside>
    </main>
  );
});

// The statistics over the ticks: of the whole simulation, or of each station.

import { memo, useMemo, useState } from "react";
import { useI18n } from "../i18n/index.ts";
import type { Init, StatRow } from "../protocol.ts";
import { latest, queues, thin } from "../stats.ts";
import { Chart, type Line } from "./Chart.tsx";
import { Choice } from "./controls.tsx";
import { STATION_COLOR, stationBodies } from "./stations.ts";

const RANGES = [0, 10_000, 2_000]; // ticks, 0 = all
const TABLE_ROWS = 14;
const COLOR = { ring: "#7ff6ff", miner: "#ffd36b", hauler: "#8fb4e8", metal: "#b9c8da", silicate: "#d98f52" };

export const Statistics = memo(function Statistics({ init, history, onExport }: { init: Init; history: readonly StatRow[]; onExport: () => void }) {
  const { t, number } = useI18n(), s = t.stats;
  const [about, setAbout] = useState<"simulation" | "stations">("simulation");
  const [range, setRange] = useState(0);
  const [view, setView] = useState<"charts" | "table">("charts");
  return (
    <main className="page statistics">
      <header>
        <h2>{t.statistics}</h2>
        <Choice label={t.statistics} value={about} onChange={setAbout} options={[{ value: "simulation", label: s.simulation }, { value: "stations", label: s.stations }]} />
        <Choice label={s.range} value={range} onChange={setRange} options={RANGES.map((n) => ({ value: n, label: n ? s.lastTicks(number(n)) : s.allTicks }))} />
        <Choice label={s.view} value={view} onChange={setView} options={[{ value: "charts", label: s.charts }, { value: "table", label: s.table }]} />
        <button disabled={history.length < 2} onClick={onExport}>{s.export}</button>
      </header>
      {history.length < 2 ? <p className="muted">{s.empty}</p>
        : about === "simulation" ? <OfSimulation init={init} history={history} range={range} table={view === "table"} />
          : <OfStations init={init} history={history} range={range} table={view === "table"} />}
    </main>
  );
});

interface Shown { init: Init; history: readonly StatRow[]; range: number; table: boolean }

function OfSimulation({ init, history, range, table }: Shown) {
  const { t, number } = useI18n(), s = t.stats;
  const [at, setAt] = useState<number | null>(null);
  const shown = useMemo(() => latest(history, range), [history, range]), rows = useMemo(() => thin(shown), [shown]);
  const now = history.at(-1)!, ticks = rows.map((r) => r[0]);
  const column = (k: Exclude<keyof StatRow & number, 10>) => rows.map((r) => r[k] as number);
  const shared = { ticks, at, onPoint: setAt };
  return (
    <>
      <div className="tiles">
        <Tile label={s.harvested} value={number(now[2])} note={s.perTickNow(number(now[1], 3))} />
        <Tile label={s.ships} value={number(now[3] + now[4])} note={s.shipsNote(number(now[3]), number(now[4]))} />
        <Tile label={s.mined} value={number(now[6] + now[7])} note={s.minedNote(number(now[6], 1), number(now[7], 1))} />
        <Tile label={s.collectors} value={number(now[5])} note={s.ofSlots(number(init.ring?.slotCount ?? 0))} />
      </div>
      {table ? (
        <Table head={[t.tick, s.powerColumn, s.harvested, s.miners, s.haulers, s.collectors, s.minedMetal, s.minedSilicate, s.deliveredMetal, s.deliveredSilicate]}
          rows={thin(shown, TABLE_ROWS).reverse().map((r) => [0, 3, 1, 0, 0, 0, 1, 1, 1, 1].map((digits, k) => number(r[k] as number, digits)))} />
      ) : (
        <div className="charts two">
          <Chart {...shared} title={s.power} digits={3} area lines={[{ name: s.ring, color: COLOR.ring, values: column(1) }]} />
          <Chart {...shared} title={s.ships} digits={0} lines={[{ name: s.miners, color: COLOR.miner, values: column(3) }, { name: s.haulers, color: COLOR.hauler, values: column(4) }]} />
          <Chart {...shared} title={s.mined} digits={1} lines={[{ name: s.metal, color: COLOR.metal, values: column(6) }, { name: s.silicate, color: COLOR.silicate, values: column(7) }]} />
          <Chart {...shared} title={s.collectorsInRing} digits={0} area lines={[{ name: s.installed, color: COLOR.ring, values: column(5) }]} />
        </div>
      )}
    </>
  );
}

const QUEUE = 0; // place of the queue in the rows below, before the columns of StationRow
const STATION_DIGITS = [1, 1, 1, 1, 0, 0, 0];
const NOTHING = STATION_DIGITS.map(() => 0); // of a station that has just been founded

function OfStations({ init, history, range, table }: Shown) {
  const { t, number, bodyName } = useI18n(), s = t.stats;
  const [at, setAt] = useState<number | null>(null);
  const [only, setOnly] = useState<number | null>(null);
  const names = stationBodies(init).map((b) => bodyName(init.bodies[b]!.name));
  // for each tick and station: queue, energy, metal, silicate, miners, haulers, collectors
  const measured = useMemo(() => {
    const queue = queues(history);
    return history.map((r, k): [number, number[][]] => [r[0], r[10].map(([, ...rest], i) => [queue[k]![i]!, ...rest])]);
  }, [history]);
  const end = measured.at(-1)![0], shown = useMemo(() => (range ? measured.filter(([tick]) => tick >= end - range) : measured), [measured, range, end]);
  const rows = useMemo(() => thin(shown), [shown]), ticks = rows.map(([tick]) => tick);
  const lines = (column: number): Line[] => names.map((name, i) => ({
    name: column === QUEUE ? name : "", color: STATION_COLOR[i]!, faded: only !== null && only !== i, values: rows.map((r) => r[1][i]?.[column] ?? 0), // nothing before it was founded
  }));
  const shared = { ticks, at, onPoint: setAt };
  const chart = (title: string, column: number) => <Chart {...shared} title={title} digits={STATION_DIGITS[column]!} width={440} height={200} level={3} lines={lines(column)} />;
  const cells = (values: number[]) => values.map((v, k) => number(v, STATION_DIGITS[k]));
  return (
    <>
      <Choice label={s.station} value={only} onChange={setOnly} options={[{ value: null, label: s.allStations },
        ...names.map((name, i) => ({ value: i, label: <><span className="swatch" style={{ background: STATION_COLOR[i] }} />{name}</> }))]} />
      {table ? (
        <Table head={[only === null ? s.stationNow : t.tick, s.queueColumn, s.energy, s.metal, s.silicate, s.minersBuilt, s.haulersBuilt, s.collectorsBuilt]}
          rows={only === null ? names.map((name, i) => [name, ...cells(measured.at(-1)![1][i] ?? NOTHING)])
            : thin(shown.filter(([, of]) => of[only]), TABLE_ROWS).reverse().map(([tick, of]) => [number(tick), ...cells(of[only]!)])} />
      ) : (
        <>
          <Chart {...shared} title={s.queue} note={s.queueNote} digits={1} width={1360} height={180} lines={lines(QUEUE)} />
          <h3 className="group">{s.stock}</h3>
          <div className="charts three">{chart(s.energy, 1)}{chart(s.metal, 2)}{chart(s.silicate, 3)}</div>
          <h3 className="group">{s.built}</h3>
          <div className="charts three">{chart(s.miners, 4)}{chart(s.haulers, 5)}{chart(s.collectors, 6)}</div>
        </>
      )}
    </>
  );
}

function Tile({ label, value, note }: { label: string; value: string; note: string }) {
  return <div className="card tile"><span className="muted">{label}</span><b>{value}</b><small>{note}</small></div>;
}

function Table({ head, rows }: { head: string[]; rows: string[][] }) {
  return (
    <div className="card table">
      <table>
        <thead><tr>{head.map((h) => <th key={h} scope="col">{h}</th>)}</tr></thead>
        <tbody>{rows.map(([first, ...others]) => <tr key={first}><th scope="row">{first}</th>{others.map((v, k) => <td key={k}>{v}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

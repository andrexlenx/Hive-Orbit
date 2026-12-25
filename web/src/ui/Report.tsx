// The results of a simulation as a page of its own: it opens without the simulator, and prints well.

import type { ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { flushSync } from "react-dom";
import { I18nContext, useI18n, type I18n } from "../i18n/index.ts";
import logo from "../logo.svg?raw";
import { SHARED_STOCK, same } from "../parameters.ts";
import type { Performative, Report, WorldEvent } from "../protocol.ts";
import { csv, stationSeries, summaries } from "../report.ts";
import { atTick } from "../files.ts";
import { thin } from "../stats.ts";
import { eventText } from "../text.ts";
import { Chart } from "./Chart.tsx";
import { written } from "./setup/fields.tsx";
import style from "./report.css?inline";

/** On white, told apart with any kind of colour vision. The order is what keeps neighbours apart. */
const COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600"];

/** The whole file. */
export function reportPage(report: Report, i18n: I18n): string {
  const place = document.createElement("div"), root = createRoot(place);
  flushSync(() => root.render(<I18nContext value={i18n}><Page report={report} /></I18nContext>));
  const body = place.innerHTML, title = document.createElement("title");
  root.unmount();
  title.textContent = i18n.t.report.title(i18n.setupName(report.setup));
  return `<!doctype html>\n<html lang="${i18n.locale}">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n${title.outerHTML}\n<style>${style}</style>\n</head>\n<body>${body}</body>\n</html>\n`;
}

function Page({ report }: { report: Report }) {
  const i18n = useI18n(), { t, number, exact, locale, setupName, bodyName } = i18n, r = t.report, s = t.stats;
  const { measures: m, setup } = report, name = setupName(setup), stations = stationSeries(report);
  const kept = thin(m.tick.map((_, k) => k)), ticks = kept.map((k) => m.tick[k]!); // rows drawn
  const last = (key: string) => m[key]?.at(-1) ?? 0;
  const still = { ticks, at: null, onPoint: () => {}, level: 3 as const, width: 500, height: 224 };
  const drawn = (values: number[]) => kept.map((k) => values[k]!);
  const chart = (title: string, digits: number, keys: string[], names = keys.map((k) => t.measures[k] ?? k)) => (
    <Chart {...still} title={title} digits={digits} area={keys.length === 1} lines={keys.map((k, i) => ({ name: names[i]!, color: COLORS[i]!, values: drawn(m[k] ?? []) }))} />
  );
  const ofStations = (title: string, digits: number, values: (x: typeof stations[number]) => number[], note?: string) => (
    <Chart {...still} title={title} note={note} digits={digits} lines={stations.map((x, i) => ({ name: bodyName(x.name), color: COLORS[i % COLORS.length]!, values: drawn(values(x)) }))} />
  );
  const column = (key: string) => (x: typeof stations[number]) => x.columns[key] ?? [];
  const end = (x: typeof stations[number], key: string) => x.columns[key]?.at(-1) ?? 0;
  const short = (x: number) => number(x, Number.isInteger(x) ? 0 : Math.abs(x) < 1 ? 4 : 2);
  const shared = report.parameters.some((p) => p.path === SHARED_STOCK && p.value === true);
  const changed = report.parameters.filter((p) => !same(p.value, p.initial));
  const parameters = (list: Report["parameters"]) => (
    <Table head={[r.parameter, r.value, r.ofWorld]} rows={list.map((p) => {
      const [label] = t.parameters.names[p.path] ?? t.setup.asteroids.fields[p.path] ?? [];
      return [<><code>{p.path}</code>{label && <small>{label}</small>}</>, written(i18n, p, p.value), written(i18n, p, p.initial)];
    })} />
  );
  const byCount = (counts: Record<string, number>) => Object.entries(counts).sort(([, a], [, b]) => b - a);
  const csvLink = (table: Report["stations"], label: string, what: string) => (
    <a download={atTick(`${name} ${what}`, report.tick, "csv")} href={`data:text/csv;charset=utf-8,${encodeURIComponent(csv(table))}`}>{label}</a>
  );
  return (
    <main>
      <header>
        <span className="logo" dangerouslySetInnerHTML={{ __html: logo }} />
        <div>
          <h1>{name}</h1>
          <p>{r.about(number(report.tick), setupName({ name: "", world: setup.world }), String(setup.seed))}</p>
          <p className="muted">{r.written(new Date().toLocaleString(locale, { dateStyle: "long", timeStyle: "short" }))}, {r.lastMeasure(number(last("tick")))}</p>
        </div>
        <nav aria-label={r.data}>
          <span className="muted">{r.dataNote}</span>
          {csvLink(m, r.simulationData, "simulation")}
          {csvLink(report.stations, r.stationData, "stations")}
        </nav>
      </header>

      <section>
        <h2>{r.simulation}</h2>
        <div className="tiles">
          <Tile label={s.harvested} value={number(last("harvested"))} note={s.perTickNow(number(last("power"), 3))} />
          <Tile label={s.collectors} value={number(last("collectors"))} note={s.ofSlots(number(report.slots))} />
          <Tile label={s.mined} value={number(last("mined_metal") + last("mined_silicate"))} note={s.minedNote(number(last("mined_metal"), 1), number(last("mined_silicate"), 1))} />
          <Tile label={s.ships} value={number(last("miners") + last("haulers"))} note={s.shipsNote(number(last("miners")), number(last("haulers")))} />
        </div>
        <div className="charts">
          {chart(s.power, 3, ["power"], [s.ring])}
          {chart(s.collectorsInRing, 0, ["collectors"], [s.installed])}
          {chart(s.mined, 1, ["mined_metal", "mined_silicate"], [s.metal, s.silicate])}
          {chart(r.delivered, 1, ["delivered_metal", "delivered_silicate"], [s.metal, s.silicate])}
          {chart(s.ships, 0, ["miners", "haulers"])}
          {chart(r.activity, 0, ["exploring", "digging", "full", "queueing"])}
          {chart(r.trouble, 0, ["stranded", "lost"])}
        </div>
        <h3>{r.allMeasures}</h3>
        <Table head={[r.measure, r.first, r.last, r.least, r.most, r.mean]}
          rows={summaries(report).map((x) => [t.measures[x.name] ?? x.name, short(x.first), short(x.last), short(x.least), short(x.most), short(x.mean)])} />
      </section>

      <section>
        <h2>{r.stations}</h2>
        <Table head={[s.station, r.since, t.level, s.queueColumn, s.energy, s.metal, s.silicate, s.minersBuilt, s.haulersBuilt, s.collectorsBuilt]}
          rows={stations.map((x) => [bodyName(x.name), number(x.since), number(end(x, "level")), number(x.queue.at(-1) ?? 0, 1),
            ...["energy", "metal", "silicate"].map((k) => number(end(x, k), 1)), ...["miners", "haulers", "collectors"].map((k) => number(end(x, k)))])} />
        <div className="charts">
          {ofStations(s.queue, 1, (x) => x.queue, s.queueNote)}
          {ofStations(r.levels, 0, column("level"))}
          {ofStations(s.energy, 1, column("energy"))}
          {ofStations(s.metal, 1, column("metal"))}
          {ofStations(s.silicate, 1, column("silicate"))}
          {ofStations(s.collectorsBuilt, 0, column("collectors"))}
        </div>
      </section>

      <section>
        <h2>{r.communication}</h2>
        <div className="charts">
          {chart(r.calls, 0, ["calls", "served", "unanswered", "unheard"])}
          {chart(r.messages, 0, ["messages"])}
        </div>
        <Table head={[r.kind, r.count]} rows={[
          ...byCount(report.messages).map(([p, n]) => [t.performatives[p as Performative] ?? p, number(n)]),
          [<>{r.undelivered}<small>{r.undeliveredNote}</small></>, number(report.undelivered)],
        ]} />
      </section>

      <section>
        <h2>{r.events}</h2>
        {Object.keys(report.events).length === 0 ? <p className="muted">{r.noEvents}</p>
          : <Table head={[r.kind, r.count]} rows={byCount(report.events).map(([kind, n]) => [t.happened[kind] ?? kind, number(n)])} />}
        {report.news.length > 0 && (
          <details open={report.news.length <= 20}>
            <summary>{r.timeline(number(report.news.length))}</summary>
            <ul>{report.news.map((e: WorldEvent, k) => <li key={k}>{eventText(e, (ship) => report.hulls[ship] ?? "", i18n)}</li>)}</ul>
          </details>
        )}
      </section>

      <section>
        <h2>{r.configuration}</h2>
        <h3>{r.initial}</h3>
        <p className="muted">{shared ? t.setup.resourcesShared : t.setup.resourcesNote}</p>
        <Table head={[r.parameter, r.value]} rows={[
          [t.setup.stations, number(setup.stations)], [t.setup.miners, number(setup.ships.miner)], [t.setup.haulers, number(setup.ships.hauler)],
          [t.metal, exact(setup.stock.metal)], [t.silicate, exact(setup.stock.silicate)], [t.setup.energy, exact(setup.stock.energy)],
          [t.setup.worldScale, `${exact(setup.worldScale)}×`], [t.setup.slots, number(report.slots)], [t.setup.seed, String(setup.seed)],
        ]} />
        <h3>{r.changed}</h3>
        {changed.length ? parameters(changed) : <p className="muted">{r.noneChanged}</p>}
        <details>
          <summary>{r.parameters(number(report.parameters.length))}</summary>
          {parameters(report.parameters)}
        </details>
      </section>
    </main>
  );
}

function Tile({ label, value, note }: { label: string; value: string; note: string }) {
  return <div className="card tile"><span className="muted">{label}</span><b>{value}</b><small>{note}</small></div>;
}

function Table({ head, rows }: { head: string[]; rows: ReactNode[][] }) {
  return (
    <div className="table">
      <table>
        <thead><tr>{head.map((h) => <th key={h} scope="col">{h}</th>)}</tr></thead>
        <tbody>{rows.map(([first, ...others], k) => <tr key={k}><th scope="row">{first}</th>{others.map((v, j) => <td key={j}>{v}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

import { useEffect, useMemo, useRef, useState } from "react";
import { Connection } from "./connection.ts";
import { createI18n, initialLocale, locales, saveLocale, type I18n } from "./i18n/index.ts";
import { PROTOCOL_VERSION, type Command, type Init, type Message, type ServerError, type WorldEvent } from "./protocol.ts";
import { Scene } from "./scene.ts";
import { World, type Frame, type Selection } from "./world.ts";

const WORLD_SCALES = [1, 4, 8, 16, 32];

/** Kept as data, so that it changes language with the rest of the interface. */
type Notice = WorldEvent | ServerError | { type: "protocol_mismatch" };

export function App() {
  const host = useRef<HTMLDivElement>(null);
  const scene = useRef<Scene | null>(null);
  const connection = useRef<Connection | null>(null);
  const [locale, setLocale] = useState(initialLocale);
  const [init, setInit] = useState<Init | null>(null);
  const [frame, setFrame] = useState<Frame | null>(null);
  const [connected, setConnected] = useState(false);
  const [paused, setPaused] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [selection, setSelection] = useState<Selection>(null);
  const [following, setFollowing] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);
  const i18n = useMemo(() => createI18n(locale), [locale]);
  const { t, number } = i18n;

  useEffect(() => {
    let alive = true, lastPanel = 0;
    const select = (s: Selection) => {
      if (scene.current) { scene.current.selection = s; scene.current.following = false; }
      setSelection(s);
    };
    const receive = (m: Message) => {
      switch (m.type) {
        case "init":
          if (m.protocol !== PROTOCOL_VERSION) { setNotice({ type: "protocol_mismatch" }); return; }
          select(null);
          setNotice(null);
          scene.current?.load(new World(m));
          setInit(m);
          break;
        case "snapshot":
          scene.current?.receive(m, performance.now());
          setPaused(m.paused);
          setSpeed(m.speed);
          break;
        case "route":
          scene.current?.world?.setRoute(m);
          break;
        case "event":
          scene.current?.world?.handle(m);
          if (m.kind !== "arrival") setNotice(m); // arrivals are routine
          break;
        case "error":
          setNotice(m);
      }
    };
    void Scene.create(host.current!, select, (f) => {
      const now = performance.now();
      if (now - lastPanel < 150) return; // panels do not need 60 Hz
      lastPanel = now;
      setFrame(f);
      setFollowing(scene.current?.following ?? false);
    }).then((s) => {
      if (!alive) { s.destroy(); return; }
      scene.current = s;
      connection.current = new Connection(receive, setConnected);
    });
    return () => {
      alive = false;
      connection.current?.close();
      scene.current?.destroy();
      scene.current = null;
    };
  }, []);

  useEffect(() => { scene.current?.setLabels(i18n.bodyName); }, [i18n, init]);
  useEffect(() => { document.documentElement.lang = i18n.locale; }, [i18n]);

  const send = (c: Command) => connection.current?.send(c);
  const scales = init ? [...new Set([...WORLD_SCALES, init.worldScale])].sort((a, b) => a - b) : [];

  return (
    <main>
      <div ref={host} className="scene" />
      <section className="panel controls" aria-label={t.simulation}>
        <h1>{t.title}</h1>
        {!connected && <p className="notice">{t.waitingForServer}</p>}
        {init && (
          <>
            <label>
              {t.scenario}
              <select value={init.scenario} onChange={(e) => send({ command: "restart", scenario: e.target.value })}>
                {init.scenarios.map((s) => <option key={s} value={s}>{t.scenarios[s] ?? s}</option>)}
              </select>
            </label>
            <label>
              {t.worldScale}
              <select value={init.worldScale} onChange={(e) => send({ command: "restart", worldScale: Number(e.target.value) })}>
                {scales.map((s) => <option key={s} value={s}>{number(s, Number.isInteger(s) ? 0 : 1)}×</option>)}
              </select>
            </label>
            <div className="row">
              <button onClick={() => send({ command: "pause", value: !paused })}>{paused ? t.resume : t.pause}</button>
              <div className="group" role="group" aria-label={t.speed}>
                {init.speeds.map((v) => (
                  <button key={v} aria-pressed={v === speed} onClick={() => send({ command: "speed", value: v })}>{v}×</button>
                ))}
              </div>
            </div>
            <dl>
              <dt>{t.tick}</dt><dd>{number(Math.floor(frame?.tick ?? 0))}</dd>
              <dt>{t.bodies}</dt><dd>{number(init.bodies.length)}</dd>
              <dt>{t.ships}</dt><dd>{number(init.ships.length)}</dd>
            </dl>
            <button onClick={() => scene.current?.showAll()}>{t.showAll}</button>
          </>
        )}
        {Object.keys(locales).length > 1 && (
          <label>
            {t.languageLabel}
            <select value={i18n.locale} onChange={(e) => { saveLocale(e.target.value); setLocale(e.target.value); }}>
              {Object.entries(locales).map(([code, m]) => <option key={code} value={code}>{m.language}</option>)}
            </select>
          </label>
        )}
        {notice && <p className="notice" role="status">{noticeText(notice, init, i18n)}</p>}
      </section>
      {init && frame && selection && (
        <Details init={init} frame={frame} selection={selection} following={following} i18n={i18n}
          onFollow={() => scene.current?.zoomToSelection()} />
      )}
    </main>
  );
}

function noticeText(n: Notice, init: Init | null, { t, number, bodyName, shipName }: I18n): string {
  if (n.type === "protocol_mismatch") return t.protocolMismatch;
  if (n.type === "error") return t.errors[n.code];
  const tick = number(n.tick), ship = shipName(init?.ships[n.ship]?.hull ?? "", n.ship);
  switch (n.kind) {
    case "impact": return t.events.impact(tick, ship, bodyName(n.data.body));
    case "arrival": return "";
    default: return t.events[n.kind](tick, ship);
  }
}

function Details({ init, frame, selection, following, i18n, onFollow }: {
  init: Init; frame: Frame; selection: NonNullable<Selection>; following: boolean; i18n: I18n; onFollow: () => void;
}) {
  const { t, number, percent, bodyName, shipName } = i18n;
  const rows: [string, string][] = [];
  let title = "";
  if (selection.type === "body") {
    const b = init.bodies[selection.id], p = frame.bodies[selection.id];
    if (!b || !p) return null;
    title = bodyName(b.name);
    rows.push([t.kind, t.kinds[b.kind]]);
    if (b.spectralClass) rows.push([t.spectralClass, t.spectralClasses[b.spectralClass]]);
    rows.push([t.radius, t.units(number(b.radius, 1))]);
    const parent = init.bodies[b.parent], q = frame.bodies[b.parent];
    if (b.orbit && parent && q) {
      rows.push([t.orbits, bodyName(parent.name)], [t.distance, t.units(number(Math.hypot(p.x - q.x, p.y - q.y), 1))],
        [t.eccentricity, number(b.orbit.e, 2)], [t.period, t.ticks(number(2 * Math.PI / Math.abs(b.orbit.n)))]);
    }
  } else {
    const s = frame.ships.find((k) => k.id === selection.id), info = init.ships[selection.id];
    if (!s || !info) return null;
    title = shipName(info.hull, s.id);
    const parkedAt = init.bodies[s.parkedAt], destination = s.route && init.bodies[s.route.target];
    rows.push([t.status, s.lost ? t.lost : parkedAt ? t.parkedAt(bodyName(parkedAt.name)) : s.route ? t.travelling : t.coasting]);
    if (s.route && destination) {
      rows.push([t.destination, bodyName(destination.name)],
        [t.arrivesIn, t.ticks(number(Math.max(0, Math.ceil(s.route.arrival - frame.tick))))]);
    }
    rows.push([t.energy, percent(s.energy)], [t.load, percent(s.load)],
      [t.distanceFromStar, t.units(number(Math.hypot(s.x, s.y), 1))], [t.velocity, t.unitsPerTick(number(s.speed, 2))]);
  }
  return (
    <section className="panel details" aria-label={t.selection}>
      <h2>{title}</h2>
      <dl>{rows.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      <button onClick={onFollow} disabled={following}>{following ? t.following : t.zoomAndFollow}</button>
    </section>
  );
}

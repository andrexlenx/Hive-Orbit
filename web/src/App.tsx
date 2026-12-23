import { useEffect, useMemo, useRef, useState } from "react";
import { Connection } from "./connection.ts";
import { createI18n, initialLocale, locales, saveLocale, type I18n } from "./i18n/index.ts";
import {
  PROTOCOL_VERSION, SHIP_STATUS, type AclMessage, type Beacon, type Command, type Content, type Init, type Message,
  type ServerError, type WorldEvent,
} from "./protocol.ts";
import { Scene } from "./scene.ts";
import { World, type DrawnShip, type Frame, type Selection } from "./world.ts";

const WORLD_SCALES = [1, 4, 8, 16, 32];
const MESSAGES_SHOWN = 7;
/** Events worth a notice: the others are routine. */
const NEWS = new Set<WorldEvent["kind"]>(["impact", "left_world", "derelict", "exchange"]);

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
      scene.current?.select(s);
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
        case "ship":
          scene.current?.world?.addShip(m);
          break;
        case "route":
          scene.current?.world?.setRoute(m);
          break;
        case "message":
          scene.current?.world?.hear(m, performance.now());
          break;
        case "beacon":
          scene.current?.world?.beacons.set(m.body, m);
          break;
        case "event":
          scene.current?.world?.handle(m);
          if (NEWS.has(m.kind)) setNotice(m);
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
  const scales = init ? [...new Set([...WORLD_SCALES.filter((k) => k >= init.minWorldScale), init.worldScale])].sort((a, b) => a - b) : [];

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
            {init.maxStations > 1 && (
              <label>
                {t.stations}
                <select value={init.stations} onChange={(e) => send({ command: "restart", stations: Number(e.target.value) })}>
                  {Array.from({ length: init.maxStations }, (_, k) => <option key={k} value={k + 1}>{number(k + 1)}</option>)}
                </select>
              </label>
            )}
            <div className="row">
              <button onClick={() => send({ command: "pause", value: !paused })}>{paused ? t.resume : t.pause}</button>
              <div className="group" role="group" aria-label={t.speed}>
                {init.speeds.map((v) => (
                  <button key={v} aria-pressed={v === speed} onClick={() => send({ command: "speed", value: v })}>{number(v, Number.isInteger(v) ? 0 : 1)}×</button>
                ))}
              </div>
            </div>
            <dl>
              <dt>{t.tick}</dt><dd>{number(Math.floor(frame?.tick ?? 0))}</dd>
              <dt>{t.bodies}</dt><dd>{number(init.bodies.length)}</dd>
              <dt>{t.ships}</dt><dd>{number(init.ships.filter((s) => s.hull !== "collector").length)}</dd>
              <dt>{t.derelicts}</dt>
              <dd>{number(frame?.ships.filter((s) => s.status === SHIP_STATUS.derelict).length ?? 0)}</dd>
              {init.ring && frame && (
                <>
                  <dt>{t.collectors}</dt>
                  <dd>{t.outOf(number(frame.ships.filter((s) => s.status === SHIP_STATUS.installed).length), number(init.ring.slotCount))}</dd>
                  <dt>{t.ringPower}</dt><dd>{number(frame.power, 3)}</dd>
                  <dt>{t.harvested}</dt><dd>{number(frame.harvested, 1)}</dd>
                </>
              )}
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
      {init && frame && (
        <div className="side">
          {selection && (
            <Details init={init} frame={frame} selection={selection} following={following} i18n={i18n}
              beacon={selection.type === "body" ? scene.current?.world?.beacons.get(selection.id) : undefined}
              onFollow={() => scene.current?.zoomToSelection()} />
          )}
          <Messages world={scene.current?.world ?? null} selection={selection} i18n={i18n} />
        </div>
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
    case "exchange": return t.events.exchange(tick, ship, shipName(init?.ships[n.data.other]?.hull ?? "", n.data.other));
    case "left_world": case "derelict": return t.events[n.kind](tick, ship);
    default: return "";
  }
}

function shipStatus(s: DrawnShip, init: Init, { t, bodyName, shipName, percent }: I18n): string {
  const body = init.bodies[s.parkedAt], name = body ? bodyName(body.name) : "";
  switch (s.status) {
    case SHIP_STATUS.lost: return t.lost;
    case SHIP_STATUS.braking: return t.braking;
    case SHIP_STATUS.derelict: return t.derelict;
    case SHIP_STATUS.installed: return s.opening < 1 ? t.opening(percent(s.opening)) : t.installed;
    case SHIP_STATUS.docked: return t.dockedAt(name);
    case SHIP_STATUS.parked:
      if (s.partner >= 0) return t.besideShip(shipName(init.ships[s.partner]?.hull ?? "", s.partner));
      if (body?.kind === "station") return t.waitingAt(name);
      return init.ships[s.id]?.hull === "miner" ? t.landedOn(name) : t.parkedAt(name);
    default: return s.route ? t.travelling : t.coasting;
  }
}

/** The agent of what is selected, with the name it has in the messages. */
function agentOf(selection: Selection, init: Init): string | null {
  if (!selection) return null;
  if (selection.type === "ship") return `${init.ships[selection.id]?.hull}-${selection.id + 1}`;
  const body = init.bodies[selection.id];
  return body?.kind === "station" ? body.name : null;
}

function contentText(c: Content, init: Init, { t, number, percent, bodyName, agentName }: I18n): string {
  const amount = (x: { metal: number; silicate: number }) => number(x.metal + x.silicate, 1);
  if ("action" in c) {
    switch (c.action) {
      case "pick-up": return t.contents.pickUp(amount(c.cargo), bodyName(c.asteroid));
      case "rescue": return t.contents.rescue(agentName(c.ship));
      case "dock": return t.contents.dock(amount(c.cargo));
      case "fill-arc": {
        const slots = init.ring?.slotCount ?? 1; // the arc can go past the last one
        return t.contents.fillArc(number(c.first + 1), number(((c.first + c.slots - 1) % slots) + 1));
      }
    }
  }
  if ("predicate" in c) {
    return c.predicate === "need" ? t.contents.need(bodyName(c.station), percent(c.metal), percent(c.silicate), number(c.queue))
      : t.contents.siteReport(number(c.sites.length));
  }
  switch (c.concept) {
    case "terminal": return t.contents.terminal(number(c.number + 1));
    case "offer": return (c.cargo < 0 ? t.contents.handover : t.contents.offer)(number(Math.abs(c.cargo), 1), number(c.energy, 1), number(c.arrival));
    case "reason": return t.reasons[c.code];
  }
}

/** The latest messages: of the agent selected, or of all. */
function Messages({ world, selection, i18n }: { world: World | null; selection: Selection; i18n: I18n }) {
  const { t, number, agentName } = i18n;
  if (!world) return null;
  const agent = agentOf(selection, world.init);
  const concerns = ({ sender, receiver }: AclMessage) => !agent || sender === agent || receiver.includes(agent);
  const latest = world.messages.filter((m) => concerns(m.message)).slice(-MESSAGES_SHOWN).reverse();
  const listeners = (names: string[]) => {
    const first = agent && names.includes(agent) ? agent : names[0] ?? "";
    return names.length > 1 ? `${agentName(first)}, ${t.others(number(names.length - 1))}` : agentName(first);
  };
  return (
    <section className="panel messages" aria-label={t.messages}>
      <h2>{agent ? t.messagesOf(agentName(agent)) : t.messages}</h2>
      {latest.length === 0 && <p className="muted">{t.noMessages}</p>}
      <ol>
        {latest.map(({ tick, message: m }) => (
          <li key={m["reply-with"]}>
            <span className="muted">{number(tick)} · {agentName(m.sender)} → {listeners(m.receiver)}</span>
            <span><b className={m.performative}>{m.performative === "inform" && m.protocol ? t.done : t.performatives[m.performative]}</b> {contentText(m.content, world.init, i18n)}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}

function Details({ init, frame, selection, beacon, following, i18n, onFollow }: {
  init: Init; frame: Frame; selection: NonNullable<Selection>; beacon: Beacon | undefined; following: boolean; i18n: I18n;
  onFollow: () => void;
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
    if (b.kind === "station") {
      const count = (status: number) => number(frame.ships.filter((s) => s.parkedAt === selection.id && s.status === status).length);
      rows.push([t.waitingShips, count(SHIP_STATUS.parked)], [t.dockedShips, count(SHIP_STATUS.docked)]);
      const station = frame.stations.find((s) => s.body === selection.id);
      if (station) {
        const { metal, silicate, energy, goal } = station;
        rows.push([t.metal, number(metal, 1)], [t.silicate, number(silicate, 1)], [t.storedEnergy, number(energy, 1)]);
        if (goal) rows.push([t.nextShip, t.hulls[goal] ?? goal]);
      }
    }
    if (beacon) {
      rows.push([t.grade, percent(beacon.grade)], [t.remaining, percent(beacon.remaining)],
        [t.waitingCargo, number(beacon.waiting, 1)],
        [t.beaconAge, t.ticksAgo(number(Math.max(0, Math.floor(frame.tick) - beacon.tick)))]);
    }
    const parent = init.bodies[b.parent], q = frame.bodies[b.parent];
    if (b.orbit && parent && q) {
      rows.push([t.orbits, bodyName(parent.name)], [t.distance, t.units(number(Math.hypot(p.x - q.x, p.y - q.y), 1))],
        [t.eccentricity, number(b.orbit.e, 2)], [t.period, t.ticks(number(2 * Math.PI / Math.abs(b.orbit.n)))]);
    }
  } else {
    const s = frame.ships.find((k) => k.id === selection.id), info = init.ships[selection.id];
    if (!s || !info) return null;
    title = shipName(info.hull, s.id);
    const collector = info.hull === "collector";
    const destination = s.route && (s.route.ringSlot >= 0 ? t.ringSlot(number(s.route.ringSlot + 1)) : s.route.partner >= 0
      ? shipName(init.ships[s.route.partner]?.hull ?? "", s.route.partner)
      : bodyName(init.bodies[s.route.target]?.name ?? ""));
    rows.push([t.status, shipStatus(s, init, i18n)]);
    if (s.state && !collector) rows.push([t.task, t.states[s.state]]);
    if (s.route && destination) {
      rows.push([t.destination, destination],
        [t.arrivesIn, t.ticks(number(Math.max(0, Math.ceil(s.route.arrival - frame.tick))))]);
    }
    rows.push([t.energy, percent(s.energy)]);
    if (!collector) rows.push([t.load, percent(s.load)]);
    rows.push([t.distanceFromStar, t.units(number(Math.hypot(s.x, s.y), 1))], [t.velocity, t.unitsPerTick(number(s.speed, 2))]);
  }
  return (
    <section className="panel details" aria-label={t.selection}>
      <h2>{title}</h2>
      <dl>{rows.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      <button onClick={onFollow} disabled={following}>{following ? t.following : t.zoomAndFollow}</button>
    </section>
  );
}

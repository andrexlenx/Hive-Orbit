import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Connection } from "./connection.ts";
import { I18nContext, createI18n, initialLocale } from "./i18n/index.ts";
import {
  PROTOCOL_VERSION, type Command, type Init, type Message, type RingState, type SetupPage as Page, type Snapshot, type StatRow, type WorldEvent,
} from "./protocol.ts";
import { initialAnimations, saveAnimations } from "./settings.ts";
import { noticeText, type Notice } from "./text.ts";
import { CrossIcon } from "./ui/icons.tsx";
import { MapView } from "./ui/MapView.tsx";
import { RingPage } from "./ui/RingPage.tsx";
import { SetupPage } from "./ui/SetupPage.tsx";
import { Statistics } from "./ui/Statistics.tsx";
import { TopBar, type View } from "./ui/TopBar.tsx";
import { World } from "./world.ts";

/** Events worth a notice: the others are routine. */
const NEWS = new Set<WorldEvent["kind"]>(["impact", "left_world", "derelict", "exchange", "founded", "upgraded"]);
const NOTICE_MS = 12_000;

export function App() {
  const connection = useRef<Connection | null>(null);
  const [locale, setLocale] = useState(initialLocale);
  const [animations, setAnimations] = useState(initialAnimations);
  const [connected, setConnected] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);
  // the setup page or, when there is a world, the simulation
  const [page, setPage] = useState<Page | null>(null);
  const [starting, setStarting] = useState(false);
  const [world, setWorld] = useState<World | null>(null);
  const [init, setInit] = useState<Init | null>(null); // of the world: it changes when a station is founded
  const [now, setNow] = useState<Pick<Snapshot, "tick" | "paused" | "speed" | "power">>({ tick: 0, paused: false, speed: 1, power: 0 });
  const [ring, setRing] = useState<RingState | null>(null);
  const [history, setHistory] = useState<readonly StatRow[]>([]);
  const [view, setView] = useState<View>("map");
  const i18n = useMemo(() => createI18n(locale), [locale]);

  useEffect(() => {
    let current: World | null = null;
    const show = (w: World | null) => {
      current = w;
      setWorld(w);
      setInit(w?.init ?? null);
      setNotice(null);
      setStarting(false);
    };
    const receive = (m: Message) => {
      switch (m.type) {
        case "setup":
        case "init":
          if (m.protocol !== PROTOCOL_VERSION) { setNotice({ type: "protocol_mismatch" }); return; }
          setRing(null);
          setHistory([]);
          setView("map");
          if (m.type === "setup") setPage(m);
          show(m.type === "init" ? new World(m) : null);
          break;
        case "saves":
          setPage((p) => p && { ...p, saves: m.saves });
          setNotice(null);
          break;
        case "snapshot":
          current?.receive(m, performance.now());
          setNow({ tick: m.tick, paused: m.paused, speed: m.speed, power: m.power });
          break;
        case "ring": setRing(m); break;
        case "stats": setHistory((h) => [...h.slice(0, m.first), ...m.rows]); break;
        case "ship": current?.addShip(m); break;
        case "body":
          current?.setBody(m);
          setInit(current?.init ?? null);
          break;
        case "route": current?.setRoute(m); break;
        case "message": current?.hear(m, performance.now()); break;
        case "beacon": current?.beacons.set(m.body, m); break;
        case "event":
          current?.handle(m);
          if (NEWS.has(m.kind)) setNotice(m);
          break;
        case "error":
          setNotice(m);
          setStarting(false);
      }
    };
    connection.current = new Connection(receive, (c) => { setConnected(c); setStarting(false); });
    return () => connection.current?.close();
  }, []);

  useEffect(() => { document.documentElement.lang = i18n.locale; }, [i18n]);
  useEffect(() => {
    if (notice?.type !== "event") return;
    const timer = setTimeout(() => setNotice(null), NOTICE_MS);
    return () => clearTimeout(timer);
  }, [notice]);

  const send = useCallback((c: Command) => {
    if (c.command === "start") setStarting(true);
    connection.current?.send(c);
  }, []);
  const problem = !connected ? i18n.t.waitingForServer : notice && noticeText(notice, init, i18n);

  return (
    <I18nContext value={i18n}>
      {world && init ? (
        <div className="simulator">
          <TopBar name={i18n.setupName(init.setup)} view={view} {...now} speeds={init.speeds} onView={setView} send={send} onLanguage={setLocale}
            animations={animations} onAnimations={(on) => { saveAnimations(on); setAnimations(on); }} />
          {problem && (
            <div className="card toast" role="status">
              <span>{problem}</span>
              {connected && <button className="quiet square" aria-label={i18n.t.dismiss} onClick={() => setNotice(null)}><CrossIcon /></button>}
            </div>
          )}
          <MapView world={world} ring={ring} visible={view === "map"} animations={animations} />
          {view === "statistics" && <Statistics init={init} history={history} />}
          {view === "ring" && ring && <RingPage init={init} ring={ring} power={now.power} />}
        </div>
      ) : page ? <SetupPage page={page} starting={starting} notice={problem} send={send} onLanguage={setLocale} />
        : <p className="waiting">{problem ?? i18n.t.waitingForServer}</p>}
    </I18nContext>
  );
}

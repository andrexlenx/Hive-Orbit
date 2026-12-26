import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Connection } from "./connection.ts";
import { Refused, atTick, download, loadSimulation, readReport, saveSimulation } from "./files.ts";
import { I18nContext, createI18n, initialLocale } from "./i18n/index.ts";
import { Player } from "./player.ts";
import {
  PROTOCOL_VERSION, type Command, type Init, type Message, type RingState, type SetupPage as Page, type Snapshot, type StatRow, type WorldEvent,
} from "./protocol.ts";
import { initialAnimations, initialSound, saveAnimations, saveSound } from "./settings.ts";
import { Soundscape } from "./soundscape.ts";
import { noticeText, type Notice } from "./text.ts";
import { clickSound } from "./ui/clicks.ts";
import { CrossIcon } from "./ui/icons.tsx";
import { MapView } from "./ui/MapView.tsx";
import { reportPage } from "./ui/Report.tsx";
import { RingPage } from "./ui/RingPage.tsx";
import { SetupPage } from "./ui/setup/SetupPage.tsx";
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
  const [sound, setSound] = useState(initialSound);
  const [player] = useState(() => new Player(sound));
  const [connected, setConnected] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);
  // the setup page or, when there is a world, the simulation
  const [page, setPage] = useState<Page | null>(null);
  const [starting, setStarting] = useState(false);
  const [world, setWorld] = useState<World | null>(null);
  const [soundscape, setSoundscape] = useState<Soundscape | null>(null); // of the world
  const [init, setInit] = useState<Init | null>(null); // of the world: it changes when a station is founded
  const [now, setNow] = useState<Pick<Snapshot, "tick" | "paused" | "speed" | "power">>({ tick: 0, paused: false, speed: 1, power: 0 });
  const [ring, setRing] = useState<RingState | null>(null);
  const [history, setHistory] = useState<readonly StatRow[]>([]);
  const [view, setView] = useState<View>("map");
  const i18n = useMemo(() => createI18n(locale), [locale]);

  useEffect(() => {
    let current: World | null = null, heard: Soundscape | null = null, paused: boolean | null = null, inSetup = false, online = false;
    const show = (w: World | null) => {
      heard?.stop();
      if (!w) player.silence();
      current = w;
      heard = w && new Soundscape(w, player);
      paused = null;
      setWorld(w);
      setSoundscape(heard);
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
          if (m.type === "setup") {
            if (current) player.play("exit");
            setPage(m);
          } else if (inSetup) player.opening();
          inSetup = m.type === "setup";
          show(m.type === "init" ? new World(m) : null);
          break;
        case "saves":
          setPage((p) => p && { ...p, saves: m.saves });
          setNotice(null);
          break;
        case "snapshot":
          current?.receive(m, performance.now());
          heard?.snapshot(m);
          if (paused !== null && m.paused !== paused) player.play(m.paused ? "pause" : "resume");
          paused = m.paused;
          setNow({ tick: m.tick, paused: m.paused, speed: m.speed, power: m.power });
          break;
        case "ring":
          heard?.ring(m);
          setRing(m);
          break;
        case "stats": setHistory((h) => [...h.slice(0, m.first), ...m.rows]); break;
        case "ship": current?.addShip(m); break;
        case "body":
          current?.setBody(m);
          setInit(current?.init ?? null);
          break;
        case "route": current?.setRoute(m); break;
        case "message":
          current?.hear(m, performance.now());
          heard?.message(m, performance.now());
          break;
        case "beacon": current?.beacons.set(m.body, m); break;
        case "mark": current?.marks.set(m.body, m.tick); break;
        case "event":
          heard?.event(m, performance.now());
          current?.handle(m);
          if (NEWS.has(m.kind)) setNotice(m);
          break;
        case "error":
          setNotice(m);
          setStarting(false);
      }
    };
    connection.current = new Connection(receive, (c) => {
      if (online && !c) { // not at every new attempt
        if (current) player.play("offline");
        heard?.stop();
      }
      online = c;
      setConnected(c);
      setStarting(false);
    });
    return () => connection.current?.close();
  }, [player]);

  useEffect(() => { player.configure(sound); }, [player, sound]);
  useEffect(() => {
    const listeners = new AbortController();
    document.addEventListener("click", (e) => {
      const click = clickSound(e.target);
      if (click) player.play(click);
    }, { signal: listeners.signal, capture: true });
    return () => listeners.abort();
  }, [player]);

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
  /** Work on a file: if it goes wrong, the person has to know why. */
  const attempt = useCallback((work: () => Promise<void>) => {
    setNotice(null);
    work().catch((problem: unknown) => {
      setStarting(false);
      if (!(problem instanceof Refused)) throw problem;
      setNotice({ type: "error", code: problem.code });
    });
  }, []);
  const load = useCallback((file: File) => attempt(() => { setStarting(true); return loadSimulation(file); }), [attempt]);
  const exportReport = useCallback(() => attempt(async () => {
    const report = await readReport();
    download(reportPage(report, i18n), "text/html", atTick(i18n.setupName(report.setup), report.tick, "html"));
  }), [attempt, i18n]);
  const problem = !connected ? i18n.t.waitingForServer : notice && noticeText(notice, init, i18n);

  return (
    <I18nContext value={i18n}>
      {world && init && soundscape ? (
        <div className="simulator">
          <TopBar name={i18n.setupName(init.setup)} view={view} {...now} speeds={init.speeds} onView={setView} send={send} onLanguage={setLocale}
            animations={animations} onAnimations={(on) => { saveAnimations(on); setAnimations(on); }} sound={sound} onSound={(s) => { saveSound(s); setSound(s); }}
            onSave={() => attempt(() => saveSimulation(i18n.setupName(init.setup)))} onLoad={load} />
          {problem && (
            <div className="card toast" role="status">
              <span>{problem}</span>
              {connected && <button className="quiet square" aria-label={i18n.t.dismiss} onClick={() => setNotice(null)}><CrossIcon /></button>}
            </div>
          )}
          <MapView world={world} sound={soundscape} player={player} ring={ring} visible={view === "map"} animations={animations} />
          {view === "statistics" && <Statistics init={init} history={history} onExport={exportReport} />}
          {view === "ring" && ring && <RingPage init={init} ring={ring} power={now.power} />}
        </div>
      ) : page ? <SetupPage page={page} starting={starting} notice={problem} send={send} onLanguage={setLocale} onLoad={load} />
        : <p className="waiting">{problem ?? i18n.t.waitingForServer}</p>}
    </I18nContext>
  );
}

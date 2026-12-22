import { useEffect, useRef, useState } from "react";
import { Connessione } from "./connessione.ts";
import { Mondo, type Istante, type Selezione } from "./mondo.ts";
import { PROTOCOLLO, type Comando, type Init, type Messaggio } from "./protocollo.ts";
import { Scena } from "./scena.ts";

const numero = (x: number, cifre = 1) => x.toLocaleString("it-IT", { minimumFractionDigits: cifre, maximumFractionDigits: cifre, useGrouping: "always" });
const TIPI = { stella: "Stella", pianeta: "Pianeta", luna: "Luna", asteroide: "Asteroide", stazione: "Stazione" };
const CLASSI = { C: "C, carbonio", S: "S, silicati", M: "M, metalli" };
const SCENARI: Record<string, string> = { base: "Base", planetario: "Sistema planetario" };

export function App() {
  const contenitore = useRef<HTMLDivElement>(null);
  const scena = useRef<Scena | null>(null);
  const connessione = useRef<Connessione | null>(null);
  const [init, setInit] = useState<Init | null>(null);
  const [istante, setIstante] = useState<Istante | null>(null);
  const [collegato, setCollegato] = useState(false);
  const [inPausa, setInPausa] = useState(false);
  const [velocita, setVelocita] = useState(1);
  const [selezione, setSelezione] = useState<Selezione>(null);
  const [segui, setSegui] = useState(false);
  const [avviso, setAvviso] = useState<string | null>(null);

  useEffect(() => {
    let vivo = true, ultimoPannello = 0;
    const scegli = (s: Selezione) => {
      if (scena.current) { scena.current.selezione = s; scena.current.segui = false; }
      setSelezione(s);
    };
    const ricevi = (m: Messaggio) => {
      const s = scena.current!;
      switch (m.tipo) {
        case "init":
          if (m.protocollo !== PROTOCOLLO) { setAvviso("Server e interfaccia hanno versioni diverse: ricompila il frontend."); return; }
          scegli(null);
          setAvviso(null);
          setInit(m);
          s.carica(new Mondo(m));
          break;
        case "snapshot":
          s.mondo?.ricevi(m, performance.now());
          setInPausa(m.inPausa);
          setVelocita(m.velocita);
          break;
        case "event":
          setAvviso(m.evento === "impatto"
            ? `Tick ${m.tick}: la nave ${m.nave + 1} è caduta su ${String(m.dati.corpo)}`
            : `Tick ${m.tick}: la nave ${m.nave + 1} è uscita dal mondo`);
          break;
        case "errore":
          setAvviso(m.testo);
          break;
      }
    };
    void Scena.crea(contenitore.current!, scegli, (i) => {
      const ora = performance.now();
      if (ora - ultimoPannello < 150) return; // i pannelli non servono a 60 Hz
      ultimoPannello = ora;
      setIstante(i);
      setSegui(scena.current?.segui ?? false);
    }).then((s) => {
      if (!vivo) { s.distruggi(); return; }
      scena.current = s;
      connessione.current = new Connessione(ricevi, setCollegato);
    });
    return () => {
      vivo = false;
      connessione.current?.chiudi();
      scena.current?.distruggi();
      scena.current = null;
    };
  }, []);

  const invia = (c: Comando) => connessione.current?.invia(c);

  return (
    <main>
      <div ref={contenitore} className="scena" />
      <section className="pannello controlli" aria-label="Simulazione">
        <h1>Hive-Orbit</h1>
        {!collegato && <p className="avviso">In attesa del server…</p>}
        {init && (
          <>
            <label>
              Scenario
              <select value={init.scenario} onChange={(e) => invia({ comando: "riavvia", scenario: e.target.value })}>
                {init.scenari.map((s) => <option key={s} value={s}>{SCENARI[s] ?? s}</option>)}
              </select>
            </label>
            <div className="riga">
              <button onClick={() => invia({ comando: "pausa", valore: !inPausa })}>{inPausa ? "Riprendi" : "Pausa"}</button>
              <div className="gruppo" role="group" aria-label="Velocità">
                {init.velocitaPossibili.map((v) => (
                  <button key={v} aria-pressed={v === velocita} onClick={() => invia({ comando: "velocita", valore: v })}>{v}×</button>
                ))}
              </div>
            </div>
            <dl>
              <dt>Tick</dt><dd>{numero(Math.floor(istante?.tick ?? 0), 0)}</dd>
              <dt>Corpi</dt><dd>{init.corpi.length}</dd>
              <dt>Navi</dt><dd>{init.navi.length}</dd>
            </dl>
            <button onClick={() => scena.current?.inquadra()}>Mostra tutto</button>
          </>
        )}
        {avviso && <p className="avviso" role="status">{avviso}</p>}
      </section>
      {init && istante && selezione && (
        <Dettagli init={init} istante={istante} selezione={selezione} segui={segui}
          suSegui={() => scena.current?.avvicina()} />
      )}
    </main>
  );
}

function Dettagli({ init, istante, selezione, segui, suSegui }: {
  init: Init; istante: Istante; selezione: NonNullable<Selezione>; segui: boolean; suSegui: () => void;
}) {
  const righe: [string, string][] = [];
  let titolo = "";
  if (selezione.genere === "corpo") {
    const c = init.corpi[selezione.id], p = istante.corpi[selezione.id];
    if (!c || !p) return null;
    titolo = c.nome;
    righe.push(["Tipo", TIPI[c.tipo]]);
    if (c.dati.classe) righe.push(["Classe", CLASSI[c.dati.classe]]);
    righe.push(["Raggio", `${numero(c.raggio)} u`]);
    const g = init.corpi[c.genitore], pg = istante.corpi[c.genitore];
    if (c.orbita && g && pg) {
      righe.push(["Orbita attorno a", g.nome], ["Distanza", `${numero(Math.hypot(p.x - pg.x, p.y - pg.y))} u`],
        ["Eccentricità", numero(c.orbita.e, 2)], ["Periodo", `${numero(2 * Math.PI / Math.abs(c.orbita.n), 0)} tick`]);
    }
  } else {
    const n = istante.navi.find((k) => k.id === selezione.id), info = init.navi[selezione.id];
    if (!n || !info) return null;
    titolo = `${info.scafo === "miner" ? "Miner" : "Hauler"} ${n.id + 1}`;
    righe.push(["Stato", n.persa ? "Persa" : "In volo, motori spenti"],
      ["Distanza dalla stella", `${numero(Math.hypot(n.x, n.y))} u`], ["Velocità", `${numero(n.velocita, 3)} u/tick`]);
  }
  return (
    <section className="pannello dettagli" aria-label="Selezione">
      <h2>{titolo}</h2>
      <dl>{righe.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      <button onClick={suSegui} disabled={segui}>{segui ? "Vista agganciata" : "Avvicina e segui"}</button>
    </section>
  );
}

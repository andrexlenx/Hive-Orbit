import { Application, Container, FillGradient, Graphics, Text } from "pixi.js";
import type { Istante, Mondo, Selezione } from "./mondo.ts";
import { anomaliaEccentrica, puntoOrbita, type Punto } from "./orbite.ts";
import type { Corpo, Init } from "./protocollo.ts";

// Colori presi dai token di Orbit.
const C = {
  spazio: 0x060d1f, stella: 0xe8f4ff, testo: 0x9fb3cc, orbita: 0x22d3ee, cianoChiaro: 0x7ff6ff,
  soleCentro: 0xfff4c2, soleMedio: 0xffc23d, soleBordo: 0xff7a1a, corona: 0xffb347,
  scafo: 0xf2f5f8, scafoOmbra: 0x8a95a3, giallo: 0xffd36b, persa: 0xff3b30,
};
const ASTEROIDE = { C: 0x5d6471, S: 0xb58a63, M: 0xa9b7c6 } as const;
const SCAFO: Record<string, number> = { hauler: C.scafo, miner: C.giallo };

const PIXEL_MINIMI: Record<Corpo["tipo"], number> = { stella: 5, pianeta: 4, luna: 2.5, asteroide: 1.3, stazione: 5 };
const LUNGHEZZA_NAVE = 1.22;
const PIXEL_NAVE = 12;
const DISEGNO = 200; // raggio a cui si disegnano i corpi: PixiJS sceglie i lati dei cerchi da qui
const ZOOM_MASSIMO = 220; // pixel per unità

interface Voce { nodo: Container; raggio: number; etichetta: Text | null }

/** Generatore deterministico: la forma di un asteroide dipende solo dal suo seme. */
function casuale(seme: number): () => number {
  let s = seme >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 2 ** 32;
  };
}

const radiale = (tappe: [number, number, number][], raggio = 0.5) => new FillGradient({
  type: "radial", center: { x: 0.5, y: 0.5 }, innerRadius: 0, outerCenter: { x: 0.5, y: 0.5 }, outerRadius: raggio,
  textureSpace: "local",
  colorStops: tappe.map(([offset, colore, alfa]) => ({
    offset, color: `rgba(${colore >> 16},${(colore >> 8) & 255},${colore & 255},${alfa})`,
  })),
});

/** Disegna un corpo con raggio DISEGNO: la scena lo scala poi in pixel. */
function disegnaCorpo(c: Corpo): Container {
  const g = new Graphics();
  const cerchio = (x: number, y: number, r: number) => g.circle(x * DISEGNO, y * DISEGNO, r * DISEGNO);
  const poligono = (punti: number[]) => g.poly(punti.map((v) => v * DISEGNO));
  switch (c.tipo) {
    case "stella":
      cerchio(0, 0, 2.1).fill(radiale([[0, C.corona, 0.75], [0.46, C.corona, 0.5], [0.62, C.corona, 0.16], [1, C.corona, 0]]));
      cerchio(0, 0, 1).fill(radiale([[0, C.soleCentro, 1], [0.55, C.soleMedio, 1], [1, C.soleBordo, 1]]));
      break;
    case "pianeta":
    case "luna":
      cerchio(0, 0, 1.18).fill({ color: C.stella, alpha: 0.12 });
      cerchio(0, 0, 1).fill(c.dati.colore ?? "#b3b0a6");
      cerchio(-0.28, -0.32, 0.55).fill({ color: 0xffffff, alpha: 0.14 });
      break;
    case "asteroide": {
      const r = casuale(c.dati.forma ?? 0), punti: number[] = [];
      const f1 = r() * 6.28, f2 = r() * 6.28, lati = 14;
      for (let k = 0; k < lati; k++) {
        const th = (k / lati) * 2 * Math.PI;
        const d = 0.88 + 0.1 * Math.sin(2 * th + f1) + 0.06 * Math.sin(3 * th + f2) + 0.08 * (r() - 0.5);
        punti.push(d * Math.cos(th), d * Math.sin(th));
      }
      poligono(punti).fill(ASTEROIDE[c.dati.classe ?? "C"]);
      cerchio(-0.2, 0.15, 0.2).fill({ color: 0x000814, alpha: 0.3 });
      cerchio(0.3, -0.25, 0.13).fill({ color: 0x000814, alpha: 0.3 });
      break;
    }
    case "stazione": {
      const ottagono = (r: number) => Array.from({ length: 8 }, (_, k) => {
        const th = Math.PI / 8 + (k * Math.PI) / 4;
        return [r * Math.cos(th), r * Math.sin(th)];
      }).flat();
      poligono([-0.95, -0.09, 0.95, -0.09, 0.95, 0.09, -0.95, 0.09]).fill(C.scafoOmbra);
      poligono([-0.09, -0.95, 0.09, -0.95, 0.09, 0.95, -0.09, 0.95]).fill(C.scafoOmbra);
      poligono(ottagono(0.6)).fill(C.scafo);
      poligono(ottagono(0.38)).fill(0x323b48);
      cerchio(0, 0, 0.2).fill(C.cianoChiaro);
      break;
    }
  }
  return g;
}

/** Nave lunga 1, prua a destra. Segnaposto fino agli sprite di Orbit. */
function disegnaNave(scafo: string): Container {
  const g = new Graphics();
  g.poly([0.5, 0, 0.12, -0.17, -0.42, -0.17, -0.5, -0.1, -0.5, 0.1, -0.42, 0.17, 0.12, 0.17]).fill(SCAFO[scafo] ?? C.scafo);
  g.rect(-0.36, -0.09, 0.4, 0.18).fill(0x323b48);
  return g;
}

export class Scena {
  mondo: Mondo | null = null;
  selezione: Selezione = null;
  segui = false;
  private centro: Punto = { x: 0, y: 0 };
  private scala = 1; // pixel per unità
  private readonly app: Application;
  private readonly suSelezione: (s: Selezione) => void;
  private readonly suIstante: (i: Istante) => void;
  private readonly sfondo = new Graphics();
  private readonly linee = new Graphics();
  private readonly livelloCorpi = new Container();
  private readonly livelloNavi = new Container();
  private readonly mirino = new Graphics();
  private readonly etichette = new Container();
  private corpi: Voce[] = [];
  private navi = new Map<number, Container>();
  private ultimo: Istante | null = null;
  private readonly ascolti = new AbortController();

  static async crea(
    contenitore: HTMLElement, suSelezione: (s: Selezione) => void, suIstante: (i: Istante) => void,
  ): Promise<Scena> {
    const app = new Application();
    await app.init({ resizeTo: contenitore, background: C.spazio, antialias: true, autoDensity: true, resolution: Math.min(devicePixelRatio, 2) });
    contenitore.append(app.canvas);
    return new Scena(app, suSelezione, suIstante);
  }

  private constructor(app: Application, suSelezione: (s: Selezione) => void, suIstante: (i: Istante) => void) {
    this.app = app;
    this.suSelezione = suSelezione;
    this.suIstante = suIstante;
    app.stage.addChild(this.sfondo, this.linee, this.livelloCorpi, this.livelloNavi, this.mirino, this.etichette);
    this.disegnaSfondo();
    app.renderer.on("resize", () => this.disegnaSfondo());
    this.comandi(app.canvas);
    app.ticker.add(() => this.fotogramma());
  }

  distruggi(): void {
    this.ascolti.abort();
    this.app.destroy({ removeView: true }, { children: true });
  }

  carica(mondo: Mondo): void {
    this.mondo = mondo;
    this.ultimo = null;
    for (const l of [this.livelloCorpi, this.livelloNavi, this.etichette]) {
      for (const figlio of l.removeChildren()) figlio.destroy({ children: true });
    }
    this.navi.clear();
    this.corpi = mondo.init.corpi.map((c) => {
      const nodo = this.livelloCorpi.addChild(disegnaCorpo(c));
      const etichetta = c.tipo === "asteroide" || c.tipo === "stella" ? null : this.etichette.addChild(new Text({
        text: c.nome,
        style: { fill: C.testo, fontSize: 12, fontFamily: '"Space Grotesk", system-ui, sans-serif' },
      }));
      return { nodo, raggio: c.raggio, etichetta };
    });
    // la stella e i pianeti restano sopra gli asteroidi
    mondo.init.corpi.forEach((c, i) => { if (c.tipo !== "asteroide") this.livelloCorpi.addChild(this.corpi[i]!.nodo); });
    this.inquadra();
  }

  /** Tutto il mondo nello schermo. */
  inquadra(): void {
    if (!this.mondo) return;
    this.segui = false;
    this.centro = { x: 0, y: 0 };
    this.scala = this.scalaMinima() * 2;
  }

  /** Avvicina la vista all'entità selezionata. */
  avvicina(): void {
    const s = this.selezione;
    if (!this.mondo || !s) return;
    const r = s.genere === "corpo" ? this.mondo.init.corpi[s.id]!.raggio : LUNGHEZZA_NAVE;
    this.scala = Math.min(ZOOM_MASSIMO, Math.min(this.app.screen.width, this.app.screen.height) / (r * 8));
    this.segui = true;
  }

  private scalaMinima(): number {
    const { width, height } = this.app.screen;
    return (0.48 * Math.min(width, height)) / (this.mondo?.init.bordo ?? 1) / 2;
  }

  private aSchermo(p: Punto): Punto {
    // y del mondo verso l'alto, y dello schermo verso il basso
    return {
      x: (p.x - this.centro.x) * this.scala + this.app.screen.width / 2,
      y: (this.centro.y - p.y) * this.scala + this.app.screen.height / 2,
    };
  }

  private disegnaSfondo(): void {
    const { width, height } = this.app.screen, r = casuale(7);
    this.sfondo.clear();
    for (let k = 0; k < (width * height) / 5000; k++) {
      this.sfondo.circle(r() * width, r() * height, 0.5 + r() * 0.7).fill({ color: C.stella, alpha: 0.15 + r() * 0.5 });
    }
  }

  private posizione(s: Selezione, i: Istante): Punto | undefined {
    if (!s) return undefined;
    return s.genere === "corpo" ? i.corpi[s.id] : i.navi.find((n) => n.id === s.id);
  }

  private fotogramma(): void {
    const mondo = this.mondo, i = mondo?.istante(performance.now());
    if (!mondo || !i) return;
    this.ultimo = i;
    const scelto = this.posizione(this.selezione, i);
    if (this.segui && scelto) this.centro = { x: scelto.x, y: scelto.y };

    this.disegnaLinee(mondo.init, i);
    this.corpi.forEach((v, k) => {
      const p = this.aSchermo(i.corpi[k]!), tipo = mondo.init.corpi[k]!.tipo;
      const r = Math.max(v.raggio * this.scala, PIXEL_MINIMI[tipo]);
      v.nodo.position.set(p.x, p.y);
      v.nodo.scale.set(r / DISEGNO);
      if (v.etichetta) {
        const g = mondo.init.corpi[k]!.genitore;
        const padre = g >= 0 ? this.aSchermo(i.corpi[g]!) : null;
        // le lune e le stazioni attaccate al loro pianeta non hanno spazio per il nome
        v.etichetta.visible = !padre || Math.hypot(p.x - padre.x, p.y - padre.y) > 34;
        v.etichetta.position.set(Math.round(p.x + r * 1.18 + 6), Math.round(p.y - 8));
      }
    });
    for (const n of i.navi) {
      let nodo = this.navi.get(n.id);
      if (!nodo) {
        nodo = this.livelloNavi.addChild(disegnaNave(mondo.init.navi[n.id]?.scafo ?? "hauler"));
        this.navi.set(n.id, nodo);
      }
      const p = this.aSchermo(n);
      nodo.position.set(p.x, p.y);
      nodo.scale.set(Math.max(LUNGHEZZA_NAVE * this.scala, PIXEL_NAVE));
      nodo.rotation = -n.angolo;
      nodo.tint = n.persa ? C.persa : 0xffffff;
    }
    this.mirino.clear();
    if (scelto) {
      const p = this.aSchermo(scelto), r = this.raggioSchermo(this.selezione!) + 7;
      this.mirino.circle(p.x, p.y, r).stroke({ color: C.cianoChiaro, width: 1.5 });
    }
    this.suIstante(i);
  }

  private raggioSchermo(s: NonNullable<Selezione>): number {
    if (s.genere === "nave") return Math.max(LUNGHEZZA_NAVE * this.scala, PIXEL_NAVE) / 2;
    const c = this.mondo!.init.corpi[s.id]!;
    return Math.max(c.raggio * this.scala, PIXEL_MINIMI[c.tipo]);
  }

  private disegnaLinee(init: Init, i: Istante): void {
    const g = this.linee.clear();
    const o = this.aSchermo({ x: 0, y: 0 });
    g.circle(o.x, o.y, init.bordo * this.scala).stroke({ color: C.testo, width: 1, alpha: 0.25 });
    init.corpi.forEach((c, k) => {
      const scelto = this.selezione?.genere === "corpo" && this.selezione.id === k;
      if (!c.orbita || (c.tipo === "asteroide" && !scelto)) return;
      const centro = i.corpi[c.genitore]!, passi = 180;
      const qui = anomaliaEccentrica(c.orbita, i.tick); // vertici più fitti vicino al corpo
      const punti: number[] = [];
      for (let j = 0; j < passi; j++) {
        const u = (2 * j) / passi - 1;
        const q = puntoOrbita(c.orbita, qui + Math.PI * u ** 3);
        const p = this.aSchermo({ x: centro.x + q.x, y: centro.y + q.y });
        punti.push(p.x, p.y);
      }
      g.poly(punti, true).stroke({ color: C.orbita, width: 1, alpha: scelto ? 0.7 : 0.22 });
    });
    if (init.anello) {
      const { genitore, raggio, nSlot, n } = init.anello, centro = i.corpi[genitore]!;
      const passo = (2 * Math.PI) / nSlot, fase = n * i.tick, vuoto = 0.12 * passo;
      const c = this.aSchermo(centro), r = raggio * this.scala;
      if (passo * r < 4) {
        g.circle(c.x, c.y, r).stroke({ color: C.orbita, width: 2, alpha: 0.55 });
      } else {
        for (let k = 0; k < nSlot; k++) {
          const a0 = -(fase + k * passo) - passo + vuoto, a1 = -(fase + k * passo) - vuoto;
          g.moveTo(c.x + r * Math.cos(a0), c.y + r * Math.sin(a0));
          g.lineTo(c.x + r * Math.cos(a1), c.y + r * Math.sin(a1));
        }
        g.stroke({ color: C.orbita, width: 2.5, alpha: 0.55 });
      }
    }
  }

  private comandi(canvas: HTMLCanvasElement): void {
    const opzioni = { signal: this.ascolti.signal };
    let presa: { x: number; y: number; mosso: number } | null = null;
    canvas.style.touchAction = "none";
    canvas.addEventListener("pointerdown", (e) => {
      presa = { x: e.clientX, y: e.clientY, mosso: 0 };
      canvas.setPointerCapture(e.pointerId);
    }, opzioni);
    canvas.addEventListener("pointermove", (e) => {
      if (!presa) return;
      const dx = e.clientX - presa.x, dy = e.clientY - presa.y;
      presa = { x: e.clientX, y: e.clientY, mosso: presa.mosso + Math.hypot(dx, dy) };
      if (presa.mosso < 4) return;
      this.segui = false;
      this.centro = { x: this.centro.x - dx / this.scala, y: this.centro.y + dy / this.scala };
    }, opzioni);
    canvas.addEventListener("pointerup", (e) => {
      if (presa && presa.mosso < 4) this.scegli(e.offsetX, e.offsetY);
      presa = null;
    }, opzioni);
    canvas.addEventListener("pointercancel", () => { presa = null; }, opzioni);
    canvas.addEventListener("wheel", (e) => {
      e.preventDefault();
      const righe = e.deltaMode === WheelEvent.DOM_DELTA_LINE ? 16 : 1;
      const nuova = Math.min(ZOOM_MASSIMO, Math.max(this.scalaMinima(), this.scala * Math.exp(-e.deltaY * righe * 0.0015)));
      if (!this.segui) { // il punto sotto il cursore resta fermo
        const dx = e.offsetX - this.app.screen.width / 2, dy = e.offsetY - this.app.screen.height / 2;
        const k = 1 / this.scala - 1 / nuova;
        this.centro = { x: this.centro.x + dx * k, y: this.centro.y - dy * k };
      }
      this.scala = nuova;
    }, { ...opzioni, passive: false });
  }

  private scegli(x: number, y: number): void {
    const i = this.ultimo;
    if (!i || !this.mondo) return;
    let migliore: Selezione = null, minima = Infinity;
    const prova = (s: NonNullable<Selezione>, p: Punto, precedenza: number) => {
      const q = this.aSchermo(p), d = Math.hypot(q.x - x, q.y - y);
      if (d <= this.raggioSchermo(s) + 8 && d - precedenza < minima) { minima = d - precedenza; migliore = s; }
    };
    i.corpi.forEach((p, id) => prova({ genere: "corpo", id }, p, 0));
    i.navi.forEach((n) => prova({ genere: "nave", id: n.id }, n, 1000)); // le navi stanno sopra
    this.suSelezione(migliore);
  }
}

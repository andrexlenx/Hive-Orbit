import { hermite, posizioniCorpi, type Punto } from "./orbite.ts";
import { NAVE_PERSA, type Init, type RigaNave, type Snapshot } from "./protocollo.ts";

export type Selezione = { genere: "corpo" | "nave"; id: number } | null;
export interface NaveDisegnata extends Punto { id: number; angolo: number; persa: boolean; velocita: number }
export interface Istante { tick: number; corpi: Punto[]; navi: NaveDisegnata[] }

/** Tiene gli ultimi due snapshot e ricostruisce il mondo tra l'uno e l'altro. */
export class Mondo {
  readonly init: Init;
  private da: Snapshot | null = null;
  private a: Snapshot | null = null;
  private arrivo = 0;
  private durata = 100; // ms tra gli ultimi due snapshot

  constructor(init: Init) { this.init = init; }

  ricevi(s: Snapshot, ora: number): void {
    if (this.a && s.tick > this.a.tick) {
      this.durata = Math.min(Math.max(ora - this.arrivo, 50), 250);
      this.da = this.a;
      this.arrivo = ora;
    } else {
      this.da = s; // pausa o cambio di velocità: nessun tratto da percorrere
      this.arrivo = ora;
    }
    this.a = s;
  }

  istante(ora: number): Istante | null {
    const { da, a } = this;
    if (!da || !a) return null;
    const u = Math.min((ora - this.arrivo) / this.durata, 1);
    const dt = a.tick - da.tick, tick = da.tick + u * dt;
    const prima = new Map(da.navi.map((r) => [r[0], r]));
    return {
      tick,
      corpi: posizioniCorpi(this.init.corpi, tick),
      navi: a.navi.map((r) => this.nave(prima.get(r[0]) ?? r, r, dt, u)),
    };
  }

  private nave(r0: RigaNave, r1: RigaNave, dt: number, u: number): NaveDisegnata {
    const giro = Math.atan2(Math.sin(r1[5] - r0[5]), Math.cos(r1[5] - r0[5]));
    const persa = r1[6] === NAVE_PERSA;
    return {
      id: r1[0],
      x: persa ? r1[1] : hermite(r0[1], r0[3], r1[1], r1[3], dt, u),
      y: persa ? r1[2] : hermite(r0[2], r0[4], r1[2], r1[4], dt, u),
      angolo: r0[5] + giro * u,
      persa,
      velocita: Math.hypot(r1[3], r1[4]),
    };
  }
}

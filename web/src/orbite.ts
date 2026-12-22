// Stesse formule di fisica/orbite.py: il test in test/orbite.test.ts le confronta.

import type { Corpo, Orbita } from "./protocollo.ts";

export interface Punto { x: number; y: number }

export function anomaliaEccentrica(o: Orbita, t: number): number {
  const giro = 2 * Math.PI;
  let m = (o.m0 + Math.abs(o.n) * t) % giro;
  if (m > Math.PI) m -= giro;
  if (m < -Math.PI) m += giro;
  let ecc = m + o.e * Math.sin(m);
  for (let k = 0; k < 30; k++) {
    const passo = (ecc - o.e * Math.sin(ecc) - m) / (1 - o.e * Math.cos(ecc));
    ecc -= passo;
    if (Math.abs(passo) < 1e-13) break;
  }
  return ecc;
}

export function posizioneRelativa(o: Orbita, t: number): Punto {
  return puntoOrbita(o, anomaliaEccentrica(o, t));
}

/** Punto dell'orbita per una data anomalia eccentrica: serve anche a disegnarla. */
export function puntoOrbita(o: Orbita, ecc: number): Punto {
  const verso = o.n < 0 ? -1 : 1;
  const x = o.a * (Math.cos(ecc) - o.e);
  const y = verso * o.a * Math.sqrt(1 - o.e * o.e) * Math.sin(ecc);
  const c = Math.cos(o.omega), s = Math.sin(o.omega);
  return { x: c * x - s * y, y: s * x + c * y };
}

/** Posizioni assolute di tutti i corpi al tick t (anche frazionario). */
export function posizioniCorpi(corpi: readonly Corpo[], t: number): Punto[] {
  const fatte: (Punto | undefined)[] = new Array(corpi.length);
  const calcola = (i: number): Punto => {
    const nota = fatte[i];
    if (nota) return nota;
    const corpo = corpi[i]!;
    let p: Punto = { x: 0, y: 0 };
    if (corpo.orbita && corpo.genitore >= 0) {
      const g = calcola(corpo.genitore), r = posizioneRelativa(corpo.orbita, t);
      p = { x: g.x + r.x, y: g.y + r.y };
    }
    fatte[i] = p;
    return p;
  };
  return corpi.map((_, i) => calcola(i));
}

/** Curva di Hermite tra due stati distanti dt tick; u va da 0 a 1. */
export function hermite(p0: number, v0: number, p1: number, v1: number, dt: number, u: number): number {
  const u2 = u * u, u3 = u2 * u;
  return (2 * u3 - 3 * u2 + 1) * p0 + (u3 - 2 * u2 + u) * dt * v0
    + (3 * u2 - 2 * u3) * p1 + (u3 - u2) * dt * v1;
}

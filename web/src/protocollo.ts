// Messaggi scambiati con server/sessione.py. Cambiarli insieme.

export const PROTOCOLLO = 1;

export interface Orbita { a: number; e: number; omega: number; m0: number; n: number }

export interface Corpo {
  nome: string;
  tipo: "stella" | "pianeta" | "luna" | "asteroide" | "stazione";
  raggio: number;
  raggioVietato: number;
  genitore: number; // -1 = nessuno
  orbita: Orbita | null;
  dati: { colore?: string; classe?: "C" | "S" | "M"; forma?: number };
}

export interface Anello { genitore: number; raggio: number; nSlot: number; n: number }

export interface Init {
  tipo: "init"; protocollo: number; nome: string; scenario: string; scenari: string[];
  velocitaPossibili: number[]; seed: number; bordo: number;
  corpi: Corpo[]; anello: Anello | null;
  navi: { id: number; scafo: string; raggio: number }[];
  campiNave: string[];
}

/** id, x, y, vx, vy, angolo, stato */
export type RigaNave = [number, number, number, number, number, number, number];
export const NAVE_PERSA = 1;

export interface Snapshot {
  tipo: "snapshot"; tick: number; inPausa: boolean; velocita: number; navi: RigaNave[];
}
export interface EventoMondo {
  tipo: "event"; tick: number; evento: string; nave: number; dati: Record<string, unknown>;
}
export interface Errore { tipo: "errore"; testo: string }
export type Messaggio = Init | Snapshot | EventoMondo | Errore;

export type Comando =
  | { comando: "pausa"; valore: boolean }
  | { comando: "velocita"; valore: number }
  | { comando: "riavvia"; scenario?: string; seed?: number };

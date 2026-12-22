import type { Comando, Messaggio } from "./protocollo.ts";

/** WebSocket che si ricollega da solo se il server viene riavviato. */
export class Connessione {
  private ws: WebSocket | null = null;
  private chiusa = false;
  private attesa: ReturnType<typeof setTimeout> | undefined;
  private readonly suMessaggio: (m: Messaggio) => void;
  private readonly suStato: (collegato: boolean) => void;

  constructor(suMessaggio: (m: Messaggio) => void, suStato: (collegato: boolean) => void) {
    this.suMessaggio = suMessaggio;
    this.suStato = suStato;
    this.apri();
  }

  private apri(): void {
    const schema = location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${schema}://${location.host}/ws`);
    this.ws = ws;
    ws.onopen = () => this.suStato(true);
    ws.onmessage = (e) => this.suMessaggio(JSON.parse(e.data as string) as Messaggio);
    ws.onclose = () => {
      if (this.chiusa) return;
      this.suStato(false);
      this.attesa = setTimeout(() => this.apri(), 1000);
    };
  }

  invia(c: Comando): void {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(c));
  }

  chiudi(): void {
    this.chiusa = true;
    clearTimeout(this.attesa);
    this.ws?.close();
  }
}

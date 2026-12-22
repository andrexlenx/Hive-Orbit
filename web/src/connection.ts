import type { Command, Message } from "./protocol.ts";

/** WebSocket that reconnects on its own when the server restarts. */
export class Connection {
  private ws: WebSocket | null = null;
  private closed = false;
  private retry: ReturnType<typeof setTimeout> | undefined;
  private readonly onMessage: (m: Message) => void;
  private readonly onStatus: (connected: boolean) => void;

  constructor(onMessage: (m: Message) => void, onStatus: (connected: boolean) => void) {
    this.onMessage = onMessage;
    this.onStatus = onStatus;
    this.open();
  }

  private open(): void {
    const scheme = location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${scheme}://${location.host}/ws`);
    this.ws = ws;
    ws.onopen = () => this.onStatus(true);
    ws.onmessage = (e) => this.onMessage(JSON.parse(e.data as string) as Message);
    ws.onclose = () => {
      if (this.closed) return;
      this.onStatus(false);
      this.retry = setTimeout(() => this.open(), 1000);
    };
  }

  send(c: Command): void {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(c));
  }

  close(): void {
    this.closed = true;
    clearTimeout(this.retry);
    this.ws?.close();
  }
}

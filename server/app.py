"""FastAPI: un WebSocket su /ws e i file del frontend compilato."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

from .sessione import ComandoNonValido, Sessione

INTERVALLO = 0.1  # secondi tra due snapshot
CARTELLA_WEB = Path(__file__).resolve().parent.parent / "web" / "dist"
log = logging.getLogger("uvicorn.error")


def crea_app(sessione: Sessione | None = None) -> FastAPI:
    sessione = sessione or Sessione()
    client: set[WebSocket] = set()

    async def trasmetti(messaggi: list[dict[str, Any]]) -> None:
        for m in messaggi:
            testo = json.dumps(m, separators=(",", ":"))
            for ws in list(client):
                try:
                    await ws.send_text(testo)
                except (WebSocketDisconnect, RuntimeError):
                    client.discard(ws)

    async def ciclo() -> None:
        prossimo = time.monotonic()
        while True:
            if client:  # senza nessuno collegato il mondo resta fermo
                await trasmetti(sessione.passo())
            prossimo = max(prossimo + INTERVALLO, time.monotonic())
            await asyncio.sleep(prossimo - time.monotonic())

    def controlla(attivita: asyncio.Task[None]) -> None:
        if not attivita.cancelled() and attivita.exception():
            log.error("la simulazione si è fermata", exc_info=attivita.exception())

    @contextlib.asynccontextmanager
    async def durata(_: FastAPI):
        attivita = asyncio.create_task(ciclo())
        attivita.add_done_callback(controlla)
        yield
        attivita.cancel()

    app = FastAPI(title="Hive-Orbit", lifespan=durata)

    @app.websocket("/ws")
    async def ws(websocket: WebSocket) -> None:
        await websocket.accept()
        await websocket.send_json(sessione.init())
        await websocket.send_json(sessione.snapshot())
        client.add(websocket)
        try:
            while True:
                try:
                    await trasmetti(sessione.comando(json.loads(await websocket.receive_text())))
                except (ComandoNonValido, json.JSONDecodeError) as errore:
                    await websocket.send_json({"tipo": "errore", "testo": str(errore)})
        except WebSocketDisconnect:
            pass
        finally:
            client.discard(websocket)

    if CARTELLA_WEB.is_dir():
        app.mount("/", StaticFiles(directory=CARTELLA_WEB, html=True), name="web")
    return app

"""FastAPI: a WebSocket on /ws and the files of the compiled frontend."""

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

from .lobby import Lobby
from .session import InvalidCommand

SNAPSHOT_INTERVAL = 0.1  # seconds between two snapshots
WEB_DIR = Path(__file__).resolve().parent.parent / "web" / "dist"
log = logging.getLogger("uvicorn.error")


def create_app(lobby: Lobby | None = None) -> FastAPI:
    lobby = lobby or Lobby()
    clients: set[WebSocket] = set()
    turn = asyncio.Lock()  # what a new client receives must not miss, or mix with, what goes to all

    async def broadcast(messages: list[dict[str, Any]]) -> None:
        for m in messages:
            text = json.dumps(m, separators=(",", ":"))
            for ws in list(clients):
                try:
                    await ws.send_text(text)
                except (WebSocketDisconnect, RuntimeError):
                    clients.discard(ws)

    async def loop() -> None:
        due = time.monotonic()
        while True:
            async with turn:
                if clients:  # the world stands still while nobody is connected
                    await broadcast(lobby.advance())
            due = max(due + SNAPSHOT_INTERVAL, time.monotonic())
            await asyncio.sleep(due - time.monotonic())

    def report_failure(task: asyncio.Task[None]) -> None:
        if not task.cancelled() and task.exception():
            log.error("the simulation stopped", exc_info=task.exception())

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI):
        task = asyncio.create_task(loop())
        task.add_done_callback(report_failure)
        yield
        task.cancel()

    app = FastAPI(title="Hive-Orbit", lifespan=lifespan)

    @app.websocket("/ws")
    async def ws(websocket: WebSocket) -> None:
        await websocket.accept()
        try:
            async with turn:
                for message in lobby.hello():
                    await websocket.send_json(message)
                clients.add(websocket)
            while True:
                try:
                    command = json.loads(await websocket.receive_text())
                    async with turn:
                        await broadcast(lobby.command(command))
                except json.JSONDecodeError:
                    await websocket.send_json({"type": "error", "code": "invalid_command"})
                except InvalidCommand as error:
                    await websocket.send_json({"type": "error", "code": error.code})
        except WebSocketDisconnect:
            pass
        finally:
            clients.discard(websocket)

    if WEB_DIR.is_dir():
        app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
    return app

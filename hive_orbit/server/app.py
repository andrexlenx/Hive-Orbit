"""FastAPI: a WebSocket on /ws, what is saved and loaded as a file, and the files of the compiled frontend."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .lobby import Lobby
from .session import InvalidCommand
from .session_file import write_session

SNAPSHOT_INTERVAL = 0.1  # seconds between two snapshots
LARGEST_FILE = 1 << 28  # bytes
FILE_TYPE = "application/zip"
WEB_DIR = Path(__file__).resolve().parents[2] / "web" / "dist"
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

    @app.exception_handler(InvalidCommand)
    async def refuse(_: Request, error: InvalidCommand) -> JSONResponse:
        return JSONResponse({"type": "error", "code": error.code}, 400)

    @app.get("/session")
    async def save() -> Response:
        """The file of the simulation under way."""
        async with turn:
            if lobby.session is None:
                raise InvalidCommand("invalid_command")
            tick, data = lobby.session.engine.tick, write_session(lobby.session)
        return Response(data, media_type=FILE_TYPE, headers={"X-Tick": str(tick)})

    @app.post("/session")
    async def load(request: Request) -> Response:
        """Go on from a file. The type is there because no other site can send it from the browser."""
        if request.headers.get("content-type") != FILE_TYPE:
            raise InvalidCommand("invalid_session")
        data = bytearray()
        async for part in request.stream():
            data += part
            if len(data) > LARGEST_FILE:
                raise InvalidCommand("invalid_session")
        async with turn:
            await broadcast(lobby.load(bytes(data)))
        return Response(status_code=204)

    @app.get("/statistics")
    async def statistics() -> dict[str, Any]:
        async with turn:
            if lobby.session is None:
                raise InvalidCommand("invalid_command")
            return lobby.session.report()

    if WEB_DIR.is_dir():
        app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
    return app

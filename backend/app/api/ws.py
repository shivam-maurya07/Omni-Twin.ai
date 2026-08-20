from __future__ import annotations

import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

import app.runtime as runtime

log = logging.getLogger("omnitwin.ws")
ws_router = APIRouter()


@ws_router.websocket("/ws/twin")
async def twin_ws(websocket: WebSocket):
    await runtime.manager.connect(websocket)
    try:
        # send an immediate snapshot so the UI doesn't wait for the next tick
        await websocket.send_json({"type": "snapshot", "data": runtime.twin_state.snapshot()})
        while True:
            # the connection is push-only from the server's side; we still
            # read to detect client disconnects promptly
            await websocket.receive_text()
    except WebSocketDisconnect:
        runtime.manager.disconnect(websocket)
    except Exception:
        log.exception("websocket error")
        runtime.manager.disconnect(websocket)

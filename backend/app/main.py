from __future__ import annotations

import asyncio
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import app.runtime as runtime
from app.api.routes import router as api_router
from app.api.ws import ws_router
from app.config import DB_SNAPSHOT_EVERY_N_TICKS, TICK_SECONDS
from app.db import init_db
from app.ml.predict import ensure_models
from app.persistence import persist_alerts, persist_snapshot, seed_station_config

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("omnitwin.main")

app = FastAPI(
    title="OmniTwin.ai",
    description="Predictive & Prescriptive Digital Twin for Automotive Assembly Lines (hackathon prototype)",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
app.include_router(ws_router)

_tick_task: asyncio.Task | None = None


async def _tick_loop():
    while True:
        try:
            interval = max(0.05, TICK_SECONDS / max(runtime.SIM_SPEED["value"], 0.1))
            await asyncio.sleep(interval)
            if not runtime.twin_state.running:
                continue

            async with runtime.state_lock:
                prev_alert_count = len(runtime.twin_state.alerts)
                runtime.engine.tick()
                new_alerts = runtime.twin_state.alerts[prev_alert_count:]
                do_snapshot = runtime.twin_state.tick % DB_SNAPSHOT_EVERY_N_TICKS == 0
                snapshot_payload = runtime.twin_state.snapshot()

            persist_alerts(new_alerts)
            if do_snapshot:
                persist_snapshot(runtime.twin_state)

            await runtime.manager.broadcast({"type": "snapshot", "data": snapshot_payload})
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("tick loop error (continuing)")


@app.on_event("startup")
async def on_startup():
    global _tick_task
    log.info("OmniTwin.ai backend starting up...")
    init_db()
    seed_station_config(runtime.twin_state)

    log.info("Ensuring ML models are trained (this can take ~10-30s on first run)...")
    ensure_models()

    runtime.twin_state.running = True
    _tick_task = asyncio.create_task(_tick_loop())
    log.info("Simulation loop started. OmniTwin.ai is live.")


@app.on_event("shutdown")
async def on_shutdown():
    if _tick_task:
        _tick_task.cancel()


@app.get("/")
async def root():
    return {
        "name": "OmniTwin.ai",
        "status": "running",
        "docs": "/docs",
        "websocket": "/ws/twin",
    }

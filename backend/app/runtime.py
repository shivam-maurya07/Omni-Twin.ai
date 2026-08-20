from __future__ import annotations

import asyncio
import logging
from typing import List

from fastapi import WebSocket

from app.simulation.engine import SimulationEngine
from app.twin_state import InterventionRecord, TwinState

log = logging.getLogger("omnitwin.runtime")

twin_state = TwinState()
engine = SimulationEngine(twin_state)

# a single asyncio lock protects every mutation of twin_state so the tick
# loop and REST-triggered mutations (scenario start, intervention apply,
# reset) can never interleave mid-update
state_lock = asyncio.Lock()

SIM_SPEED = {"value": 1.0}  # multiplier applied to the tick loop's sleep interval


def record_intervention(action: str, target: int, description: str, before: dict) -> InterventionRecord:
    """Append an intervention to the in-memory log and persist it to
    SQLite. Called by both the REST endpoint and the signature demo."""
    from app.db import InterventionRecordDB, get_session

    rec = InterventionRecord(
        id=twin_state.next_intervention_id(), action=action, target=target,
        tick=twin_state.tick, description=description, before=before,
    )
    twin_state.interventions.append(rec)
    twin_state.interventions = twin_state.interventions[-40:]

    try:
        session = get_session()
        session.add(InterventionRecordDB(
            action=action, target=f"S{target:02d}", tick=twin_state.tick, description=description,
            bottleneck_before=before.get("bottleneck_probability"),
            defect_before=before.get("defect_probability"),
        ))
        session.commit()
        session.close()
    except Exception:
        log.exception("Failed to persist intervention to DB")

    return rec


class ConnectionManager:
    def __init__(self):
        self.active: List[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, payload: dict):
        dead = []
        for ws in self.active:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()

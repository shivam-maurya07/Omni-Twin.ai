from __future__ import annotations

import logging
from typing import List

from app.db import AlertRecord, StationConfig, TelemetrySnapshot, get_session
from app.twin_state import Alert, TwinState

log = logging.getLogger("omnitwin.persistence")


def seed_station_config(state: TwinState) -> None:
    try:
        session = get_session()
        if session.query(StationConfig).count() == 0:
            for st in state.stations.values():
                session.add(StationConfig(
                    sid=st.sid, name=st.name, type=st.type,
                    has_physical_sensor=int(st.has_physical_sensor),
                ))
            session.commit()
        session.close()
    except Exception:
        log.exception("failed to seed station config")


def persist_alerts(new_alerts: List[Alert]) -> None:
    if not new_alerts:
        return
    try:
        session = get_session()
        for a in new_alerts:
            session.add(AlertRecord(
                severity=a.severity, title=a.title,
                station=f"S{a.station:02d}" if a.station else None,
                tick=a.tick, message=a.message,
            ))
        session.commit()
        session.close()
    except Exception:
        log.exception("failed to persist alerts")


def persist_snapshot(state: TwinState) -> None:
    try:
        session = get_session()
        for st in state.stations.values():
            observable_temp = st.temperature if st.has_physical_sensor else st.estimated_temperature
            session.add(TelemetrySnapshot(
                tick=state.tick, station=st.sid,
                temperature=round(observable_temp, 2) if observable_temp is not None else None,
                torque=round(st.torque, 2), vibration=round(st.vibration, 3),
                cycle_time=round(st.cycle_time, 2), queue_length=st.queue_length,
                health=round(st.health, 3), defect_probability=round(st.defect_probability, 4),
                bottleneck_probability=round(st.bottleneck_probability, 4),
            ))
        session.commit()
        session.close()
    except Exception:
        log.exception("failed to persist telemetry snapshot")

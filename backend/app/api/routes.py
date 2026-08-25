from __future__ import annotations
from app.demo import finish_demo_after_manual_apply, run_signature_demo
import asyncio
import logging
log = logging.getLogger("omnitwin.routes")

from fastapi import APIRouter, HTTPException

import app.runtime as runtime
from app.causal.causal_engine import causal_dag_dict, counterfactual
from app.config import (
    ASSUMED_COST_PER_DOWNTIME_HOUR_USD, ASSUMED_COST_PER_ESCAPED_DEFECT_USD,
    ASSUMED_SECONDS_PER_TICK, MAINTENANCE_WINDOW_REQUIRED_ACTIONS,
)
from app.demo import run_signature_demo
from app.explainability.shap_explain import explain
from app.interventions.intervention_engine import (
    MaintenanceWindowRequired, apply_intervention, rank_interventions,
)
from app.ml.features import build_features
from app.ml.predict import get_bottleneck_bundle, get_defect_bundle
from app.models.schemas import (
    CounterfactualRequest, InterventionApplyRequest, ManualCheckRequest, ScenarioRequest,
    SimSpeedRequest,
)
from app.simulation.graph import NUM_STATIONS as _  # noqa: F401 (re-export sanity)
from app.simulation.manual_checklist import record_manual_check
from app.simulation.scenarios import SCENARIOS
from app.simulation.telemetry import AMBIENT_TEMP_BY_TYPE, DEFAULT_AMBIENT_TEMP

log = logging.getLogger("omnitwin.api")
router = APIRouter(prefix="/api")


# ---------------------------------------------------------------- health
@router.get("/health")
async def health():
    return {
        "status": "ok",
        "tick": runtime.twin_state.tick,
        "running": runtime.twin_state.running,
        "num_stations": len(runtime.twin_state.stations),
    }


# ---------------------------------------------------------------- stations
@router.get("/stations")
async def get_stations():
    return [s.to_public_dict() for s in runtime.twin_state.stations.values()]


@router.get("/stations/{station_id}")
async def get_station(station_id: str):
    idx = _parse_station_id(station_id)
    st = runtime.twin_state.stations.get(idx)
    if st is None:
        raise HTTPException(404, f"Unknown station {station_id}")
    payload = st.to_public_dict()
    payload["history"] = st.history_dict()
    payload["anomaly_flags"] = st.anomaly_flags
    return payload


# ---------------------------------------------------------------- vehicles
@router.get("/vehicles")
async def get_vehicles():
    return [v.to_public_dict() for v in runtime.twin_state.vehicles.values() if not v.completed][-60:]


@router.get("/vehicles/{vehicle_id}")
async def get_vehicle(vehicle_id: str):
    v = runtime.twin_state.vehicles.get(vehicle_id)
    if v is None:
        raise HTTPException(404, f"Unknown vehicle {vehicle_id}")
    payload = v.to_public_dict()
    payload["cycle_history"] = v.cycle_history
    return payload


# ---------------------------------------------------------------- alerts
@router.get("/alerts")
async def get_alerts():
    return [a.to_dict() for a in runtime.twin_state.active_alerts()]


@router.get("/alerts/trust")
async def alerts_trust():
    """Validation / trust metric: what fraction of resolved alerts turned
    out to be real (confirmed) vs noise (false_alarm). See
    TwinState.evaluate_pending_alerts / alert_trust_summary."""
    return runtime.twin_state.alert_trust_summary()


# ---------------------------------------------------------------- predictions
@router.get("/predictions")
async def get_predictions():
    stations = runtime.twin_state.stations
    ranked = sorted(
        stations.values(),
        key=lambda s: max(s.bottleneck_probability, s.defect_probability),
        reverse=True,
    )
    return [
        {
            "station": s.sid,
            "bottleneck_probability": s.bottleneck_probability,
            "defect_probability": s.defect_probability,
            "dominant_defect_class": s.dominant_defect_class,
            "risk_level": s.risk_level,
            "sensor_tier": s.sensor_tier,
        }
        for s in ranked[:12]
    ]


# ---------------------------------------------------------------- interventions
@router.get("/interventions")
async def get_interventions():
    out = []
    for i in runtime.twin_state.interventions[-20:]:
        d = i.to_dict()
        st = runtime.twin_state.stations.get(i.target)
        if st is not None:
            d["after"] = {
                "bottleneck_probability": st.bottleneck_probability,
                "defect_probability": st.defect_probability,
            }
        out.append(d)
    return out


@router.get("/interventions/recommend/{station_id}")
async def recommend_interventions(station_id: str):
    idx = _parse_station_id(station_id)
    if idx not in runtime.twin_state.stations:
        raise HTTPException(404, f"Unknown station {station_id}")
    async with runtime.state_lock:
        ranked = await asyncio.to_thread(
            rank_interventions, runtime.twin_state.stations, runtime.twin_state.propagation, idx,
        )
    return [
        {
            "action": c.action, "target": f"S{c.target:02d}", "description": c.description,
            "expected_bottleneck_delta": c.expected_bottleneck_delta,
            "expected_defect_delta": c.expected_defect_delta,
            "confidence": c.confidence,
            "requires_maintenance_window": c.requires_maintenance_window,
        }
        for c in ranked
    ]


@router.post("/interventions/apply")
async def apply_intervention_endpoint(req: InterventionApplyRequest):
    if req.target_station not in runtime.twin_state.stations:
        raise HTTPException(404, f"Unknown station S{req.target_station:02d}")
    async with runtime.state_lock:
        st = runtime.twin_state.stations[req.target_station]
        before = {
            "bottleneck_probability": st.bottleneck_probability,
            "defect_probability": st.defect_probability,
        }
        ranked = await asyncio.to_thread(
            rank_interventions, runtime.twin_state.stations, runtime.twin_state.propagation,
            req.target_station, 15, 2,
        )
        candidates = {c.action: c for c in ranked}
        description = candidates[req.action].description if req.action in candidates else f"{req.action} on S{req.target_station:02d}"
        try:
            result = apply_intervention(
                runtime.twin_state.stations, req.action, req.target_station,
                maintenance_window_open=runtime.twin_state.maintenance_window_open,
            )
        except MaintenanceWindowRequired as exc:
            raise HTTPException(409, str(exc))
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        # a root-cause fix (inspect/replace) resolves the injected fault
        # itself, not just its symptoms -- so stop reapplying it
        if req.action in ("REPLACE_TOOL", "INSPECT_STATION") and runtime.twin_state.scenario_target == req.target_station:
            runtime.twin_state.active_scenario = "normal"
            runtime.twin_state.scenario_target = None
        runtime.twin_state.record_intervention_for_alerts(req.target_station)
        rec = runtime.record_intervention(req.action, req.target_station, description, before)

        if (
            runtime.twin_state.demo_awaiting_manual_apply
            and req.target_station == runtime.twin_state.demo_awaiting_target
            and req.action == runtime.twin_state.demo_awaiting_action
        ):
            runtime.twin_state.demo_awaiting_manual_apply = False
            runtime.twin_state.demo_step_index = 6
            applied_msg = f"Applied intervention: {req.action} on S{req.target_station:02d}."
            runtime.twin_state.demo_log.append(applied_msg)
            await runtime.manager.broadcast({"type": "demo_log", "message": applied_msg, "step": 6})
            asyncio.create_task(finish_demo_after_manual_apply(runtime))

    return {"applied": True, "intervention": rec.to_dict(), "before": before}


# ---------------------------------------------------------------- explanations
@router.get("/explanations/{station_id}")
async def get_explanation(station_id: str, kind: str = "defect"):
    idx = _parse_station_id(station_id)
    st = runtime.twin_state.stations.get(idx)
    if st is None:
        raise HTTPException(404, f"Unknown station {station_id}")

    down_idx = st.downstream_index()
    ds = runtime.twin_state.stations.get(down_idx) if down_idx else None
    feat = build_features(
        cycle_time=st.cycle_time, target_cycle_time=st.target_cycle_time,
        queue_length=st.queue_length, prev_queue_length=st.queue_length,
        health=st.health, temperature=st.temperature,
        ambient_temp=AMBIENT_TEMP_BY_TYPE.get(st.type, DEFAULT_AMBIENT_TEMP),
        torque=st.torque, vibration=st.vibration, agv_delay=st.agv_delay,
        operator_dwell=st.operator_dwell, incoming_risk=st.incoming_risk,
        local_anomaly=st.local_anomaly,
        downstream_queue_length=ds.queue_length if ds else None,
        downstream_capacity=ds.capacity if ds else None,
    )
    bundle = get_defect_bundle() if kind == "defect" else get_bottleneck_bundle()
    result = await asyncio.to_thread(explain, bundle, feat)
    result["station"] = st.sid
    result["kind"] = kind
    result["current_probability"] = st.defect_probability if kind == "defect" else st.bottleneck_probability
    if st.sensor_tier == "manual" and kind == "defect":
        result["note"] = (
            "This station has no live sensor feed -- the explanation reflects the hidden "
            "physics signal a periodic manual check is sampling, not a continuous reading."
        )
    return result


# ---------------------------------------------------------------- causal / what-if
@router.get("/causal/graph")
async def get_causal_graph():
    return causal_dag_dict()


@router.post("/causal/whatif")
async def causal_whatif(req: CounterfactualRequest):
    if req.target_station not in runtime.twin_state.stations:
        raise HTTPException(404, f"Unknown station S{req.target_station:02d}")
    async with runtime.state_lock:
        result = await asyncio.to_thread(
            counterfactual, runtime.twin_state.stations, runtime.twin_state.propagation,
            req.question, req.target_station, req.horizon_ticks,
        )
    return result


# ---------------------------------------------------------------- simulation control
@router.post("/simulation/start")
async def start_simulation():
    runtime.twin_state.running = True
    return {"running": True}


@router.post("/simulation/pause")
async def pause_simulation():
    runtime.twin_state.running = False
    return {"running": False}


@router.post("/simulation/reset")
async def reset_simulation():
    async with runtime.state_lock:
        runtime.engine.reset()
        runtime.twin_state.running = True
    return {"reset": True}


@router.post("/simulation/speed")
async def set_speed(req: SimSpeedRequest):
    runtime.SIM_SPEED["value"] = max(0.25, min(8.0, req.speed))
    return {"speed": runtime.SIM_SPEED["value"]}


@router.get("/simulation/scenarios")
async def list_scenarios():
    return [
        {"key": k, "label": v["label"], "default_target": v["default_target"]}
        for k, v in SCENARIOS.items()
    ]


@router.post("/simulation/scenario")
async def set_scenario(req: ScenarioRequest):
    if req.scenario not in SCENARIOS:
        raise HTTPException(400, f"Unknown scenario '{req.scenario}'")
    async with runtime.state_lock:
        runtime.engine.start_scenario(req.scenario, target=req.target_station)
        try:
            from app.db import ScenarioEvent, get_session
            session = get_session()
            session.add(ScenarioEvent(
                scenario=req.scenario,
                target=f"S{runtime.twin_state.scenario_target:02d}" if runtime.twin_state.scenario_target else None,
                tick=runtime.twin_state.tick,
            ))
            session.commit()
            session.close()
        except Exception:
            log.exception("failed to persist scenario event")
    return {"active_scenario": runtime.twin_state.active_scenario, "target": runtime.twin_state.scenario_target}


# ---------------------------------------------------------------- demo mode
async def _run_demo_safely(runtime_module) -> None:
    try:
        await run_signature_demo(runtime_module)
    except Exception:
        log.exception("Signature demo crashed")
        runtime_module.twin_state.demo_mode_active = False
        runtime_module.twin_state.demo_log.append("Demo failed — see server logs.")

@router.post("/demo/run")
async def run_demo():
    if runtime.twin_state.demo_mode_active:
        raise HTTPException(409, "Demo already running")
    asyncio.create_task(_run_demo_safely(runtime))
    return {"started": True}


@router.get("/demo/status")
async def demo_status():
    return {
        "active": runtime.twin_state.demo_mode_active,
        "step": runtime.twin_state.demo_step_index,
        "log": runtime.twin_state.demo_log[-15:],
    }


# ---------------------------------------------------------------- virtual sensors
@router.get("/virtual-sensors")
async def virtual_sensors():
    out = []
    for st in runtime.twin_state.stations.values():
        if st.sensor_tier == "virtual":
            out.append({
                "station": st.sid,
                "sensor_tier": "virtual",
                "estimated_temperature": round(st.estimated_temperature, 1) if st.estimated_temperature is not None else None,
                "confidence": round(st.estimated_confidence, 1) if st.estimated_confidence is not None else None,
            })
    return out


# ---------------------------------------------------------------- manual checklist stations
@router.get("/manual-checks")
async def manual_checks():
    out = []
    for st in runtime.twin_state.stations.values():
        if st.sensor_tier == "manual":
            out.append({
                "station": st.sid,
                "sensor_tier": "manual",
                "last_result": st.manual_check_result,
                "last_check_tick": st.last_manual_check_tick,
                "confidence": round(st.manual_check_confidence, 1) if st.manual_check_confidence is not None else None,
            })
    return out


@router.post("/manual-check/{station_id}")
async def submit_manual_check(station_id: str, req: ManualCheckRequest):
    """An operator logs a checklist result directly -- the literal
    'operator input' workaround for a station with no automated sensing,
    available at any time (not gated by a maintenance window: performing
    an inspection doesn't touch the line)."""
    idx = _parse_station_id(station_id)
    st = runtime.twin_state.stations.get(idx)
    if st is None:
        raise HTTPException(404, f"Unknown station {station_id}")
    if st.sensor_tier != "manual":
        raise HTTPException(400, f"{station_id} is not a manual-checklist station (sensor_tier={st.sensor_tier})")
    async with runtime.state_lock:
        record_manual_check(st, runtime.twin_state.tick, req.result)
    return {"station": st.sid, "result": st.manual_check_result, "tick": st.last_manual_check_tick}


# ---------------------------------------------------------------- maintenance windows
@router.get("/maintenance/status")
async def maintenance_status():
    return {
        "open": runtime.twin_state.maintenance_window_open,
        "gated_actions": sorted(MAINTENANCE_WINDOW_REQUIRED_ACTIONS),
    }


@router.post("/maintenance/open")
async def open_maintenance_window():
    runtime.twin_state.maintenance_window_open = True
    return {"open": True}


@router.post("/maintenance/close")
async def close_maintenance_window():
    runtime.twin_state.maintenance_window_open = False
    return {"open": False}


# ---------------------------------------------------------------- analytics / stakeholder views
@router.get("/analytics/trends")
async def analytics_trends():
    """Plant-manager-level view: aggregated trend data instead of the
    floor's tick-by-tick feed. Reads from the persisted SQLite tables
    (telemetry snapshots, alerts, interventions), which is exactly what
    lets this differ from the live WebSocket feed the floor view uses."""
    from app.db import AlertRecord, InterventionRecordDB, TelemetrySnapshot, get_session

    session = get_session()
    try:
        snapshots = session.query(TelemetrySnapshot).order_by(TelemetrySnapshot.id.desc()).limit(2000).all()
        alerts = session.query(AlertRecord).order_by(AlertRecord.id.desc()).limit(500).all()
        interventions = session.query(InterventionRecordDB).order_by(InterventionRecordDB.id.desc()).limit(200).all()
    finally:
        session.close()

    by_station_alert_count: dict = {}
    for a in alerts:
        if a.station:
            by_station_alert_count[a.station] = by_station_alert_count.get(a.station, 0) + 1
    top_problem_stations = sorted(by_station_alert_count.items(), key=lambda kv: kv[1], reverse=True)[:5]

    avg_defect = (
        round(sum(s.defect_probability for s in snapshots) / len(snapshots), 4) if snapshots else None
    )
    avg_bottleneck = (
        round(sum(s.bottleneck_probability for s in snapshots) / len(snapshots), 4) if snapshots else None
    )

    return {
        "period": f"last {len(snapshots)} persisted snapshots (every {1} DB write covers several ticks)",
        "avg_bottleneck_probability": avg_bottleneck,
        "avg_defect_probability": avg_defect,
        "total_alerts": len(alerts),
        "alerts_by_severity": {
            sev: sum(1 for a in alerts if a.severity == sev) for sev in ("HIGH", "MEDIUM", "LOW")
        },
        "top_problem_stations": [{"station": s, "alert_count": c} for s, c in top_problem_stations],
        "interventions_applied": len(interventions),
        "interventions_by_action": _count_by(interventions, "action"),
        "current_throughput_rate": runtime.twin_state.throughput_rate(),
        "alert_trust": runtime.twin_state.alert_trust_summary(),
    }


@router.get("/analytics/roi")
async def analytics_roi():
    """Leadership-level view: a transparent, auditable ROI estimate.
    Every input is either a clearly-labeled assumption (app.config) or a
    number read straight off the live twin -- never a fabricated total.
    Swap the assumptions for a real plant's actuals before using this for
    anything but a demo; see app.config for where they live."""
    trust = runtime.twin_state.alert_trust_summary()
    confirmed_defect_alerts = sum(
        1 for a in runtime.twin_state.alerts if a.outcome == "confirmed" and a.kind == "defect"
    )
    interventions_applied = len(runtime.twin_state.interventions)

    escaped_defects_avoided = confirmed_defect_alerts  # each confirmed defect alert -> one caught defect
    defect_savings_usd = escaped_defects_avoided * ASSUMED_COST_PER_ESCAPED_DEFECT_USD

    # crude downtime-avoided estimate: assume each applied intervention
    # prevented, on average, one bottleneck reaching full stop for ~15
    # minutes of plant time -- deliberately conservative and labeled as such.
    assumed_minutes_saved_per_intervention = 15.0
    hours_saved = interventions_applied * assumed_minutes_saved_per_intervention / 60.0
    downtime_savings_usd = hours_saved * ASSUMED_COST_PER_DOWNTIME_HOUR_USD

    return {
        "assumptions": {
            "cost_per_escaped_defect_usd": ASSUMED_COST_PER_ESCAPED_DEFECT_USD,
            "cost_per_downtime_hour_usd": ASSUMED_COST_PER_DOWNTIME_HOUR_USD,
            "assumed_minutes_saved_per_intervention": assumed_minutes_saved_per_intervention,
            "seconds_of_plant_time_per_tick": ASSUMED_SECONDS_PER_TICK,
            "note": "Illustrative placeholders -- replace with a real plant's actuals before using this for a funding decision.",
        },
        "inputs_from_live_twin": {
            "confirmed_defect_alerts": confirmed_defect_alerts,
            "interventions_applied": interventions_applied,
            "alert_precision": trust["precision"],
        },
        "estimated_savings_usd": {
            "defects_caught_before_escape": round(defect_savings_usd, 2),
            "downtime_avoided": round(downtime_savings_usd, 2),
            "total": round(defect_savings_usd + downtime_savings_usd, 2),
        },
    }


def _count_by(rows, attr) -> dict:
    out: dict = {}
    for r in rows:
        key = getattr(r, attr)
        out[key] = out.get(key, 0) + 1
    return out


# ---------------------------------------------------------------- snapshot (REST fallback for the WS feed)
@router.get("/twin/snapshot")
async def twin_snapshot():
    return runtime.twin_state.snapshot()


def _parse_station_id(station_id: str) -> int:
    s = station_id.upper().lstrip("S")
    try:
        return int(s)
    except ValueError:
        raise HTTPException(400, f"Invalid station id '{station_id}'")

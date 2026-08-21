from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, HTTPException

import app.runtime as runtime
from app.causal.causal_engine import causal_dag_dict, counterfactual
from app.demo import run_signature_demo
from app.explainability.shap_explain import explain
from app.interventions.intervention_engine import apply_intervention, rank_interventions
from app.ml.features import build_features
from app.ml.predict import get_bottleneck_bundle, get_defect_bundle
from app.models.schemas import (
    CounterfactualRequest, InterventionApplyRequest, ScenarioRequest, SimSpeedRequest,
)
from app.simulation.graph import NUM_STATIONS as _  # noqa: F401 (re-export sanity)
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
            result = apply_intervention(runtime.twin_state.stations, req.action, req.target_station)
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        # a root-cause fix (inspect/replace) resolves the injected fault
        # itself, not just its symptoms -- so stop reapplying it
        if req.action in ("REPLACE_TOOL", "INSPECT_STATION") and runtime.twin_state.scenario_target == req.target_station:
            runtime.twin_state.active_scenario = "normal"
            runtime.twin_state.scenario_target = None
        rec = runtime.record_intervention(req.action, req.target_station, description, before)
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
    observable_temp = st.temperature if st.has_physical_sensor else st.estimated_temperature
    feat = build_features(
        cycle_time=st.cycle_time, target_cycle_time=st.target_cycle_time,
        queue_length=st.queue_length, prev_queue_length=st.queue_length,
        health=st.health, temperature=observable_temp,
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
@router.post("/demo/run")
async def run_demo():
    if runtime.twin_state.demo_mode_active:
        raise HTTPException(409, "Demo already running")
    asyncio.create_task(run_signature_demo(runtime))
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
        if not st.has_physical_sensor:
            out.append({
                "station": st.sid,
                "physical_sensor": False,
                "estimated_temperature": round(st.estimated_temperature, 1) if st.estimated_temperature is not None else None,
                "confidence": round(st.estimated_confidence, 1) if st.estimated_confidence is not None else None,
            })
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

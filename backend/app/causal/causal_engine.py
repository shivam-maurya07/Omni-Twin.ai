"""
Causal engine.

Two things live here:

1. `CAUSAL_DAG` -- a small, human-authored causal graph over the *concept*
   variables described in the pitch doc (torque variance -> tool
   condition -> cycle time -> queue growth -> downstream delay ->
   defect risk, plus temperature/vibration/AGV/material/operator
   inputs). This is exposed to the frontend so the "why" panel can show
   a legible causal story, not just a SHAP bar chart.

2. `rollout()` / `counterfactual()` -- an actual forward simulation:
   we clone the live station state, advance it N ticks with
   `step_station_physics` + the propagation engine (optionally with a
   hypothetical change applied), and read the trained models' predicted
   probabilities at the end. This is genuine "what happens if..." testing
   against the digital twin's own physics, not a lookup table.
"""
from __future__ import annotations

import copy
import random
from dataclasses import replace
from typing import Dict, List, Optional

import networkx as nx

from app.config import RANDOM_SEED
from app.ml.features import build_features
from app.ml.predict import predict_batch
from app.simulation.graph import LINE_GRAPH
from app.simulation.propagation import PropagationEngine
from app.simulation.stations import Station
from app.simulation.telemetry import AMBIENT_TEMP_BY_TYPE, DEFAULT_AMBIENT_TEMP, AnomalyConfig, step_station_physics

AMBIENT = 24.0  # fallback only; per-station ambient now comes from AMBIENT_TEMP_BY_TYPE


def build_causal_dag() -> nx.DiGraph:
    g = nx.DiGraph()
    edges = [
        ("Torque Variance", "Tool Condition"),
        ("Tool Condition", "Cycle Time"),
        ("Temperature", "Cycle Time"),
        ("Vibration", "Tool Condition"),
        ("AGV Delay", "Queue Growth"),
        ("Material Delay", "Queue Growth"),
        ("Operator Dwell", "Cycle Time"),
        ("Cycle Time", "Queue Growth"),
        ("Queue Growth", "Downstream Delay"),
        ("Downstream Delay", "Defect Risk"),
        ("Tool Condition", "Defect Risk"),
        ("Temperature", "Defect Risk"),
    ]
    g.add_edges_from(edges)
    return g


CAUSAL_DAG = build_causal_dag()


def causal_dag_dict() -> dict:
    return {
        "nodes": list(CAUSAL_DAG.nodes),
        "edges": [{"source": u, "target": v} for u, v in CAUSAL_DAG.edges],
    }


def _clone_station(st: Station) -> Station:
    clone = Station(
        index=st.index, name=st.name, type=st.type, row=st.row, col=st.col,
        has_physical_sensor=st.has_physical_sensor,
        target_cycle_time=st.target_cycle_time, cycle_time=st.cycle_time,
        capacity=st.capacity, queue_length=st.queue_length,
        temperature=st.temperature, torque=st.torque, vibration=st.vibration,
        health=st.health, agv_delay=st.agv_delay, operator_dwell=st.operator_dwell,
        local_anomaly=st.local_anomaly, incoming_risk=st.incoming_risk,
    )
    return clone


def rollout(
    stations: Dict[int, Station],
    propagation: PropagationEngine,
    horizon_ticks: int,
    overrides: Optional[Dict[int, AnomalyConfig]] = None,
    seed: int = RANDOM_SEED,
    start_tick: int = 0,
) -> Dict[int, dict]:
    """Advance a *cloned* copy of the given stations forward `horizon_ticks`
    ticks (optionally with a hypothetical anomaly override at specific
    stations) and return the model-predicted {bottleneck, defect}
    probability for every station at the end of the horizon."""
    rng = random.Random(seed)
    overrides = overrides or {}

    local_stations = {i: _clone_station(s) for i, s in stations.items()}
    local_prop = copy.deepcopy(propagation)

    prev_queue = {i: s.queue_length for i, s in local_stations.items()}

    for t in range(start_tick, start_tick + horizon_ticks):
        arrivals = local_prop.step(t)
        for i, st in local_stations.items():
            st.incoming_risk = min(1.0, st.incoming_risk * 0.5 + arrivals.get(i, 0.0))
            anomaly = overrides.get(i)
            step_station_physics(st, rng, anomaly)
            if st.local_anomaly > 0.15:
                local_prop.emit(i, st.local_anomaly, t)

            slow_factor = max(0.0, st.cycle_time / st.target_cycle_time - 1.0)
            if rng.random() < min(0.9, 0.15 + slow_factor * 1.4 + st.incoming_risk * 0.3):
                st.queue_length = min(9, st.queue_length + 1)
            elif st.queue_length > 0 and rng.random() < 0.6:
                st.queue_length -= 1

    results = {}
    feats_list = []
    station_order = list(local_stations.keys())
    for i in station_order:
        st = local_stations[i]
        succ = list(LINE_GRAPH.successors(i))
        downstream = local_stations.get(succ[0]) if succ else None
        feat = build_features(
            cycle_time=st.cycle_time, target_cycle_time=st.target_cycle_time,
            queue_length=st.queue_length, prev_queue_length=prev_queue.get(i, st.queue_length),
            health=st.health, temperature=st.temperature,
            ambient_temp=AMBIENT_TEMP_BY_TYPE.get(st.type, DEFAULT_AMBIENT_TEMP),
            torque=st.torque, vibration=st.vibration, agv_delay=st.agv_delay,
            operator_dwell=st.operator_dwell, incoming_risk=st.incoming_risk,
            local_anomaly=st.local_anomaly,
            downstream_queue_length=downstream.queue_length if downstream else None,
            downstream_capacity=downstream.capacity if downstream else None,
        )
        feats_list.append(feat)

    preds = predict_batch(feats_list)
    for idx, i in enumerate(station_order):
        st = local_stations[i]
        results[i] = {**preds[idx], "queue_length": st.queue_length, "health": st.health, "feat": feats_list[idx]}
    return results


def counterfactual(
    stations: Dict[int, Station],
    propagation: PropagationEngine,
    question: str,
    target_station: int,
    horizon_ticks: int = 15,
) -> dict:
    """Answer one of the canned 'what happens if...' questions by running
    a baseline rollout (no change) and an intervened rollout, then
    reporting the delta at the target station."""
    baseline = rollout(stations, propagation, horizon_ticks)

    override_cfg = None
    if question == "increase_torque_variance":
        override_cfg = AnomalyConfig(kind="whatif", severity=0.7, torque_var_mult=3.0, torque_bias=8.0)
    elif question == "reduce_agv_delay":
        override_cfg = AnomalyConfig(kind="whatif", severity=0.1, agv_delay_bias=-6.0)
    elif question == "inspect_station":
        override_cfg = AnomalyConfig(kind="whatif", severity=0.0, health_decay_mult=0.0)
        # inspecting also restores health a bit -- handled by caller via intervention engine
    elif question == "slow_station":
        override_cfg = AnomalyConfig(kind="whatif", severity=0.1, cycle_time_mult=1.08)
    else:
        override_cfg = AnomalyConfig(kind="whatif", severity=0.3)

    intervened = rollout(stations, propagation, horizon_ticks, overrides={target_station: override_cfg})

    b0, b1 = baseline[target_station], intervened[target_station]
    return {
        "question": question,
        "target_station": target_station,
        "baseline": {
            "bottleneck_probability": round(b0["bottleneck_probability"], 4),
            "defect_probability": round(b0["defect_probability"], 4),
        },
        "counterfactual": {
            "bottleneck_probability": round(b1["bottleneck_probability"], 4),
            "defect_probability": round(b1["defect_probability"], 4),
        },
        "delta": {
            "bottleneck_probability": round(b1["bottleneck_probability"] - b0["bottleneck_probability"], 4),
            "defect_probability": round(b1["defect_probability"] - b0["defect_probability"], 4),
        },
    }
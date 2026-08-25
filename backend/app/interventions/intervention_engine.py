from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import Dict, List, Optional

from app.causal.causal_engine import rollout
from app.config import MAINTENANCE_WINDOW_REQUIRED_ACTIONS
from app.simulation.graph import downstream_of
from app.simulation.propagation import PropagationEngine
from app.simulation.stations import Station
from app.simulation.telemetry import AnomalyConfig

INTERVENTION_TYPES = [
    "REROUTE_AGV", "REDUCE_STATION_SPEED", "INCREASE_BUFFER", "REDUCE_BUFFER",
    "INSPECT_STATION", "REPLACE_TOOL", "PAUSE_STATION",
]


class MaintenanceWindowRequired(Exception):
    """Raised when a physical/control-logic-changing action is attempted
    while no scheduled maintenance window is open. Real plants only permit
    this class of change during scheduled, infrequent windows -- see
    app.config.MAINTENANCE_WINDOW_REQUIRED_ACTIONS."""

    def __init__(self, action: str):
        self.action = action
        super().__init__(
            f"'{action}' changes physical tooling/line configuration and can only be "
            f"applied during an open scheduled maintenance window."
        )


def requires_maintenance_window(action: str) -> bool:
    return action in MAINTENANCE_WINDOW_REQUIRED_ACTIONS


@dataclass
class InterventionCandidate:
    action: str
    target: int
    expected_bottleneck_delta: float
    expected_defect_delta: float
    confidence: float
    description: str
    requires_maintenance_window: bool = False


def _override_for(action: str, target: int) -> Dict[int, AnomalyConfig]:
    """Translate a candidate action into the hypothetical AnomalyConfig
    used to roll the twin forward under that action, for ranking purposes
    only (applying the action for real happens in `apply_intervention`)."""
    if action == "REROUTE_AGV":
        return {target: AnomalyConfig(kind="whatif", severity=0.05, agv_delay_bias=-7.0)}
    if action == "REDUCE_STATION_SPEED":
        return {target: AnomalyConfig(kind="whatif", severity=0.05, cycle_time_mult=1.08)}
    if action == "INCREASE_BUFFER":
        return {target: AnomalyConfig(kind="whatif", severity=0.05)}
    if action == "REDUCE_BUFFER":
        return {target: AnomalyConfig(kind="whatif", severity=0.05, cycle_time_mult=1.02)}
    if action == "INSPECT_STATION":
        return {target: AnomalyConfig(kind="whatif", severity=0.0, health_decay_mult=0.0, torque_var_mult=0.6)}
    if action == "REPLACE_TOOL":
        return {target: AnomalyConfig(kind="whatif", severity=0.0, health_decay_mult=0.0,
                                       torque_var_mult=0.3, vibration_mult=0.3)}
    if action == "PAUSE_STATION":
        return {target: AnomalyConfig(kind="whatif", severity=0.0, cycle_time_mult=0.5, health_decay_mult=0.2)}
    return {}


def rank_interventions(
    stations: Dict[int, Station],
    propagation: PropagationEngine,
    target_station: int,
    horizon_ticks: int = 15,
    n_rollouts: int = 4,
) -> List[InterventionCandidate]:
    """Evaluate every candidate intervention by running several short
    counterfactual rollouts (different RNG seeds) and averaging the
    predicted risk reduction at the target station AND its immediate
    downstream neighbours -- then rank by combined improvement."""
    baseline_runs = [rollout(stations, propagation, horizon_ticks, seed=100 + k) for k in range(n_rollouts)]

    downstream_ids = [target_station] + [i for _, i in downstream_of(target_station, max_hops=3)]

    def avg_metric(runs, key):
        vals = []
        for run in runs:
            vals.append(statistics.mean(run[i][key] for i in downstream_ids if i in run))
        return vals

    baseline_bn = avg_metric(baseline_runs, "bottleneck_probability")
    baseline_df = avg_metric(baseline_runs, "defect_probability")

    candidates: List[InterventionCandidate] = []
    for action in INTERVENTION_TYPES:
        override = _override_for(action, target_station)
        runs = [
            rollout(stations, propagation, horizon_ticks, overrides=override, seed=100 + k)
            for k in range(n_rollouts)
        ]
        bn_vals = avg_metric(runs, "bottleneck_probability")
        df_vals = avg_metric(runs, "defect_probability")

        bn_delta = statistics.mean(baseline_bn) - statistics.mean(bn_vals)
        df_delta = statistics.mean(baseline_df) - statistics.mean(df_vals)

        combined = [b - a for a, b in zip(bn_vals, baseline_bn)]
        spread = statistics.pstdev(combined) if len(combined) > 1 else 0.0
        confidence = max(35.0, 96.0 - spread * 400.0)

        candidates.append(
            InterventionCandidate(
                action=action,
                target=target_station,
                expected_bottleneck_delta=round(bn_delta, 4),
                expected_defect_delta=round(df_delta, 4),
                confidence=round(confidence, 1),
                description=_describe(action, target_station),
                requires_maintenance_window=requires_maintenance_window(action),
            )
        )

    candidates.sort(key=lambda c: (c.expected_bottleneck_delta + c.expected_defect_delta), reverse=True)
    return candidates


def _describe(action: str, target: int) -> str:
    sid = f"S{target:02d}"
    return {
        "REROUTE_AGV": f"Reroute the AGV feeding {sid} to cut material-handling delay",
        "REDUCE_STATION_SPEED": f"Temporarily slow {sid} to relieve downstream buffer pressure",
        "INCREASE_BUFFER": f"Increase buffer capacity ahead of {sid}",
        "REDUCE_BUFFER": f"Reduce buffer ahead of {sid} to force earlier feedback",
        "INSPECT_STATION": f"Send an operator to inspect tooling at {sid}",
        "REPLACE_TOOL": f"Replace worn tooling at {sid}",
        "PAUSE_STATION": f"Briefly pause {sid} to let the line catch up",
    }[action]


def apply_intervention(
    stations: Dict[int, Station], action: str, target: int, maintenance_window_open: bool = False,
) -> dict:
    """Mutate the LIVE twin state. This is the only function in the
    codebase allowed to change station state as a side effect of a user
    action (as opposed to the tick loop).

    Raises MaintenanceWindowRequired (without mutating anything) if `action`
    is one of app.config.MAINTENANCE_WINDOW_REQUIRED_ACTIONS and
    `maintenance_window_open` is False."""
    st = stations.get(target)
    if st is None:
        raise ValueError(f"Unknown station {target}")

    if requires_maintenance_window(action) and not maintenance_window_open:
        raise MaintenanceWindowRequired(action)

    before = {
        "bottleneck_probability": st.bottleneck_probability,
        "defect_probability": st.defect_probability,
        "health": st.health,
        "agv_delay": st.agv_delay,
    }

    if action == "REROUTE_AGV":
        st.agv_delay = max(0.0, st.agv_delay * 0.15)
    elif action == "REDUCE_STATION_SPEED":
        st.target_cycle_time *= 1.08
    elif action == "INCREASE_BUFFER":
        st.capacity = min(12, st.capacity + 2)
    elif action == "REDUCE_BUFFER":
        st.capacity = max(2, st.capacity - 1)
    elif action == "INSPECT_STATION":
        st.health = min(1.0, st.health + 0.18)
        st.local_anomaly *= 0.4
    elif action == "REPLACE_TOOL":
        st.health = 1.0
        st.torque = 100.0
        st.vibration = 0.15
        st.local_anomaly = 0.0
        st.incoming_risk *= 0.3
    elif action == "PAUSE_STATION":
        st.status = "maintenance"
        st.health = min(1.0, st.health + 0.05)
    else:
        raise ValueError(f"Unknown action {action}")

    return {"action": action, "target": target, "before": before}

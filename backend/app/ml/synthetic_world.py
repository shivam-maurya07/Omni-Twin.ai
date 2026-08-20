"""
SyntheticWorldGenerator

Produces a labelled training dataset by running many short, independent,
domain-randomized trajectories of the assembly line. This is the local,
CPU-only stand-in for the "synthetic-world / domain-randomization"
concept described in the research proposal (which envisions something
like NVIDIA Cosmos / Omniverse for photoreal synthetic data). We do not
need photoreal rendering to train a tabular bottleneck/defect model --
only physically-plausible, correlated sensor trajectories -- so this
generator produces those directly and cheaply.

The class exposes a narrow interface (`generate_dataset`) so a future,
higher-fidelity generator (e.g. wrapping a Cosmos/Omniverse export) could
be swapped in without touching the training script. See
app/adapters/cosmos_adapter.py for that placeholder.

Determinism: every trajectory is derived from RANDOM_SEED + trajectory
index, so `python scripts/generate_dataset.py` always produces the exact
same dataset -- required for a reproducible demo.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import pandas as pd

from app.config import (
    BASE_CYCLE_TIME, BOTTLENECK_LABEL_HORIZON, BOTTLENECK_QUEUE_THRESHOLD,
    NUM_STATIONS, RANDOM_SEED,
)
from app.ml.features import build_features
from app.simulation.graph import LINE_GRAPH
from app.simulation.propagation import PropagationEngine
from app.simulation.stations import Station
from app.simulation.telemetry import AnomalyConfig, step_station_physics
from app.simulation.scenarios import SCENARIOS

AMBIENT = 24.0


@dataclass
class _TrajStation:
    index: int
    queue_length: int = 0
    prev_queue_length: int = 0


def _randomize_anomaly(base: AnomalyConfig, rng: random.Random) -> AnomalyConfig:
    """Domain randomization: jitter every field of a preset anomaly so no
    two training trajectories of the 'same' scenario are identical."""
    def jitter(v, lo=0.6, hi=1.6):
        return v * rng.uniform(lo, hi)

    return AnomalyConfig(
        kind=base.kind,
        severity=max(0.05, min(1.0, jitter(base.severity, 0.5, 1.3))),
        torque_bias=jitter(base.torque_bias),
        torque_var_mult=max(1.0, jitter(base.torque_var_mult)),
        temp_bias=jitter(base.temp_bias),
        vibration_mult=max(1.0, jitter(base.vibration_mult)),
        health_decay_mult=max(1.0, jitter(base.health_decay_mult)),
        cycle_time_mult=max(1.0, jitter(base.cycle_time_mult, 0.9, 1.2)),
        agv_delay_bias=jitter(base.agv_delay_bias),
        operator_dwell_bias=jitter(base.operator_dwell_bias),
    )


class SyntheticWorldGenerator:
    def __init__(self, seed: int = RANDOM_SEED):
        self.seed = seed

    def _run_trajectory(self, traj_idx: int, ticks: int) -> pd.DataFrame:
        rng = random.Random(self.seed * 1000 + traj_idx)

        stations: Dict[int, Station] = {
            i: Station(
                index=i, name=f"S{i:02d}", type="Generic", row=0, col=0,
                target_cycle_time=BASE_CYCLE_TIME * rng.uniform(0.9, 1.1),
            )
            for i in range(1, NUM_STATIONS + 1)
        }
        traj_state = {i: _TrajStation(index=i) for i in range(1, NUM_STATIONS + 1)}
        prop = PropagationEngine()

        # domain-randomized scenario selection for this trajectory
        scenario_names = [k for k in SCENARIOS if k != "normal" and SCENARIOS[k]["config"] is not None]
        anomaly_active = rng.random() < 0.75
        anomaly_target = rng.randint(3, NUM_STATIONS - 3) if anomaly_active else None
        anomaly_start = rng.randint(5, max(6, ticks // 3)) if anomaly_active else None
        anomaly_cfg = None
        if anomaly_active:
            chosen = SCENARIOS[rng.choice(scenario_names)]["config"]
            anomaly_cfg = _randomize_anomaly(chosen, rng)

        rows = []
        # rolling per-station queue history so we can build forward labels afterward
        queue_traj: Dict[int, List[int]] = {i: [] for i in range(1, NUM_STATIONS + 1)}
        defect_score_traj: Dict[int, List[float]] = {i: [] for i in range(1, NUM_STATIONS + 1)}
        feat_traj: Dict[int, List[dict]] = {i: [] for i in range(1, NUM_STATIONS + 1)}

        for t in range(ticks + BOTTLENECK_LABEL_HORIZON):
            arrivals = prop.step(t)
            for i in range(1, NUM_STATIONS + 1):
                st = stations[i]
                st.incoming_risk = min(1.0, st.incoming_risk * 0.5 + arrivals.get(i, 0.0))

                active_anomaly = None
                if anomaly_active and i == anomaly_target and t >= anomaly_start:
                    ramp = min(1.0, (t - anomaly_start) / 12.0)
                    active_anomaly = AnomalyConfig(
                        kind=anomaly_cfg.kind, severity=anomaly_cfg.severity * ramp,
                        torque_bias=anomaly_cfg.torque_bias * ramp,
                        torque_var_mult=1 + (anomaly_cfg.torque_var_mult - 1) * ramp,
                        temp_bias=anomaly_cfg.temp_bias * ramp,
                        vibration_mult=1 + (anomaly_cfg.vibration_mult - 1) * ramp,
                        health_decay_mult=1 + (anomaly_cfg.health_decay_mult - 1) * ramp,
                        cycle_time_mult=1 + (anomaly_cfg.cycle_time_mult - 1) * ramp,
                        agv_delay_bias=anomaly_cfg.agv_delay_bias * ramp,
                        operator_dwell_bias=anomaly_cfg.operator_dwell_bias * ramp,
                    )

                step_station_physics(st, rng, active_anomaly)
                if st.local_anomaly > 0.15:
                    prop.emit(i, st.local_anomaly, t)

                ts = traj_state[i]
                ts.prev_queue_length = ts.queue_length
                slow_factor = max(0.0, st.cycle_time / st.target_cycle_time - 1.0)
                if rng.random() < min(0.9, 0.15 + slow_factor * 1.4 + st.incoming_risk * 0.3):
                    ts.queue_length = min(9, ts.queue_length + 1)
                elif ts.queue_length > 0 and rng.random() < 0.6:
                    ts.queue_length -= 1
                st.queue_length = ts.queue_length

                queue_traj[i].append(ts.queue_length)
                defect_score = min(
                    0.95,
                    0.45 * st.anomaly_flags.get("torque_variance_norm", 0)
                    + 0.25 * st.anomaly_flags.get("temp_dev_norm", 0)
                    + 0.15 * st.anomaly_flags.get("vibration_norm", 0)
                    + 0.10 * min(1.0, st.agv_delay / 25.0)
                    + 0.20 * st.incoming_risk,
                )
                defect_score_traj[i].append(defect_score)

                downstream_idx = list(LINE_GRAPH.successors(i))
                downstream_idx = downstream_idx[0] if downstream_idx else None
                feat = build_features(
                    cycle_time=st.cycle_time, target_cycle_time=st.target_cycle_time,
                    queue_length=ts.queue_length, prev_queue_length=ts.prev_queue_length,
                    health=st.health, temperature=st.temperature, ambient_temp=AMBIENT,
                    torque=st.torque, vibration=st.vibration, agv_delay=st.agv_delay,
                    operator_dwell=st.operator_dwell, incoming_risk=st.incoming_risk,
                    local_anomaly=st.local_anomaly,
                    downstream_queue_length=traj_state[downstream_idx].queue_length if downstream_idx else None,
                    downstream_capacity=6 if downstream_idx else None,
                )
                feat_traj[i].append(feat)

        # forward-looking labels
        for i in range(1, NUM_STATIONS + 1):
            n = ticks
            for t in range(n):
                horizon_slice = queue_traj[i][t:t + BOTTLENECK_LABEL_HORIZON]
                bottleneck_label = int(any(q >= BOTTLENECK_QUEUE_THRESHOLD for q in horizon_slice))

                score_slice = defect_score_traj[i][t:t + BOTTLENECK_LABEL_HORIZON]
                peak_score = max(score_slice) if score_slice else 0.0
                # deterministic threshold rather than a Bernoulli draw: the
                # forecasting difficulty already comes from predicting a
                # short-horizon future peak from current-tick features, we
                # don't need to inject extra label noise on top of that.
                defect_label = int(peak_score > 0.22)

                row = dict(feat_traj[i][t])
                row["station_index"] = i
                row["trajectory"] = traj_idx
                row["tick"] = t
                row["bottleneck_label"] = bottleneck_label
                row["defect_label"] = defect_label
                rows.append(row)

        return pd.DataFrame(rows)

    def generate_dataset(self, num_trajectories: int, ticks_per_trajectory: int) -> pd.DataFrame:
        frames = [self._run_trajectory(k, ticks_per_trajectory) for k in range(num_trajectories)]
        return pd.concat(frames, ignore_index=True)

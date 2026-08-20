"""
Single source of truth for the feature vector fed to both the bottleneck
and defect models. Training (scripts/generate_dataset.py) and live
inference (app/ml/predict.py) both import FEATURE_NAMES + build_features
so the column order can never drift between train and serve.
"""
from __future__ import annotations

from typing import Optional

FEATURE_NAMES = [
    "cycle_time_ratio",
    "queue_length",
    "queue_growth_rate",
    "health",
    "temperature_dev",
    "torque_variance",
    "vibration",
    "agv_delay",
    "operator_dwell",
    "incoming_risk",
    "local_anomaly",
    "downstream_capacity_ratio",
]


def build_features(
    cycle_time: float,
    target_cycle_time: float,
    queue_length: int,
    prev_queue_length: int,
    health: float,
    temperature: float,
    ambient_temp: float,
    torque: float,
    vibration: float,
    agv_delay: float,
    operator_dwell: float,
    incoming_risk: float,
    local_anomaly: float,
    downstream_queue_length: Optional[int],
    downstream_capacity: Optional[int],
) -> dict:
    downstream_capacity_ratio = (
        1.0 - (downstream_queue_length / downstream_capacity)
        if downstream_queue_length is not None and downstream_capacity
        else 0.5
    )
    return {
        "cycle_time_ratio": cycle_time / max(target_cycle_time, 1e-6),
        "queue_length": float(queue_length),
        "queue_growth_rate": float(queue_length - prev_queue_length),
        "health": float(health),
        "temperature_dev": abs(temperature - ambient_temp) / 30.0 if temperature is not None else 0.0,
        "torque_variance": abs(torque - 100.0) / 40.0,
        "vibration": float(vibration),
        "agv_delay": float(agv_delay),
        "operator_dwell": float(operator_dwell),
        "incoming_risk": float(incoming_risk),
        "local_anomaly": float(local_anomaly),
        "downstream_capacity_ratio": float(max(0.0, min(1.0, downstream_capacity_ratio))),
    }


def feature_vector(feat: dict):
    return [feat[name] for name in FEATURE_NAMES]

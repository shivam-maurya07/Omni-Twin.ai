"""
Local telemetry / physics model for a single station.

This deliberately does NOT draw independent random numbers for each
signal. Temperature, torque, vibration, cycle time and health are coupled
so that an anomaly shows up as a believable *pattern* across multiple
sensors rather than one channel spiking in isolation -- this is what the
ML feature set and the SHAP explanations rely on downstream.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Optional

from app.simulation.stations import Station

AMBIENT_TEMP_BY_TYPE = {
    "Body Shop": 38.0,   # robotic welding heat
    "Paint Shop": 34.0,  # booths + curing ovens
}
DEFAULT_AMBIENT_TEMP = 24.0


@dataclass
class AnomalyConfig:
    """A currently-active injected anomaly targeting one station."""
    kind: str
    severity: float = 0.6          # 0..1
    torque_bias: float = 0.0
    torque_var_mult: float = 1.0
    temp_bias: float = 0.0
    vibration_mult: float = 1.0
    health_decay_mult: float = 1.0
    cycle_time_mult: float = 1.0
    agv_delay_bias: float = 0.0
    operator_dwell_bias: float = 0.0


def _clip(v, lo, hi):
    return max(lo, min(hi, v))


def step_station_physics(
    station: Station,
    rng: random.Random,
    anomaly: Optional[AnomalyConfig],
    speed_multiplier: float = 1.0,
) -> None:
    ambient = AMBIENT_TEMP_BY_TYPE.get(station.type, DEFAULT_AMBIENT_TEMP)

    torque_bias = 0.0
    torque_var_mult = 1.0
    temp_bias = 0.0
    vib_mult = 1.0
    health_decay_mult = 1.0
    cycle_mult = 1.0
    agv_bias = 0.0
    dwell_bias = 0.0
    severity = 0.0

    if anomaly is not None:
        torque_bias = anomaly.torque_bias
        torque_var_mult = anomaly.torque_var_mult
        temp_bias = anomaly.temp_bias
        vib_mult = anomaly.vibration_mult
        health_decay_mult = anomaly.health_decay_mult
        cycle_mult = anomaly.cycle_time_mult
        agv_bias = anomaly.agv_delay_bias
        dwell_bias = anomaly.operator_dwell_bias
        severity = anomaly.severity

    # --- torque: normal around 100 units, variance widens under anomaly ---
    base_std = 2.2 * torque_var_mult
    station.torque = _clip(
        100.0 + torque_bias + rng.gauss(0, base_std) - (1 - station.health) * 6.0,
        60.0, 150.0,
    )
    torque_variance_norm = _clip(abs(station.torque - 100.0) / 40.0, 0, 1)

    # --- temperature: drifts toward ambient + process heat + bias, has inertia ---
    target_temp = ambient + temp_bias + (1 - station.health) * 5.0
    station.temperature = station.temperature + (target_temp - station.temperature) * 0.18 + rng.gauss(0, 0.35)
    temp_dev_norm = _clip(abs(station.temperature - ambient) / 30.0, 0, 1)

    # --- vibration: low baseline, spikes with anomaly + degraded health ---
    vib_base = 0.15 + (1 - station.health) * 0.25
    station.vibration = _clip(vib_base * vib_mult + abs(rng.gauss(0, 0.03)), 0.02, 2.5)
    vibration_norm = _clip(station.vibration / 1.2, 0, 1)

    # --- AGV / operator ---
    station.agv_delay = _clip(max(0.0, station.agv_delay * 0.6 + agv_bias + abs(rng.gauss(0, 0.4))), 0, 25)
    station.operator_dwell = _clip(max(0.0, station.operator_dwell * 0.5 + dwell_bias + abs(rng.gauss(0, 0.3))), 0, 15)

    # --- health: slow fatigue, faster under anomaly, restored by interventions elsewhere ---
    station.health = _clip(station.health - 0.0006 * health_decay_mult - severity * 0.001, 0.05, 1.0)

    # --- cycle time: target scaled by health deficit + anomaly + AGV/operator friction ---
    health_penalty = (1 - station.health) * 0.35
    friction = (station.agv_delay + station.operator_dwell) / 60.0
    effective_target = station.target_cycle_time * (1 + health_penalty) * cycle_mult * (1 + friction)
    station.cycle_time = effective_target / max(speed_multiplier, 0.1)

    # --- local anomaly signal: weighted combination of normalized deviations ---
    local = (
        0.40 * torque_variance_norm
        + 0.25 * temp_dev_norm
        + 0.20 * vibration_norm
        + 0.15 * (1 - station.health)
    )
    station.local_anomaly = _clip(local, 0.0, 1.0)
    station.anomaly_flags = {
        "torque_variance_norm": round(torque_variance_norm, 3),
        "temp_dev_norm": round(temp_dev_norm, 3),
        "vibration_norm": round(vibration_norm, 3),
        "health_deficit": round(1 - station.health, 3),
    }


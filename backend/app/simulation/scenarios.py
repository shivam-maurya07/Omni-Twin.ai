from __future__ import annotations

from app.simulation.telemetry import AnomalyConfig

# Each scenario: (default_target_station, AnomalyConfig factory)
# `severity` ramps in gradually inside the engine rather than snapping to
# full strength instantly, so the propagation demo reads as a believable
# drift rather than an on/off switch.

SCENARIOS = {
    "normal": {
        "label": "Normal Operation",
        "default_target": None,
        "config": None,
    },
    "torque_drift": {
        "label": "Torque Drift",
        "default_target": 9,
        "config": AnomalyConfig(
            kind="torque_drift", severity=0.75,
            torque_bias=10.0, torque_var_mult=3.2,
            temp_bias=6.0, vibration_mult=1.8,
            health_decay_mult=2.6, cycle_time_mult=1.18,
        ),
    },
    "temperature_spike": {
        "label": "Temperature Spike",
        "default_target": 14,
        "config": AnomalyConfig(
            kind="temperature_spike", severity=0.7,
            temp_bias=22.0, torque_var_mult=1.3,
            vibration_mult=1.2, health_decay_mult=1.8, cycle_time_mult=1.1,
        ),
    },
    "agv_delay": {
        "label": "AGV Delay",
        "default_target": 12,
        "config": AnomalyConfig(
            kind="agv_delay", severity=0.6,
            agv_delay_bias=9.0, cycle_time_mult=1.22, health_decay_mult=1.1,
        ),
    },
    "machine_degradation": {
        "label": "Machine Degradation",
        "default_target": 18,
        "config": AnomalyConfig(
            kind="machine_degradation", severity=0.8,
            torque_var_mult=1.6, vibration_mult=2.2,
            health_decay_mult=4.0, cycle_time_mult=1.25,
        ),
    },
    "material_shortage": {
        "label": "Material Shortage",
        "default_target": 7,
        "config": AnomalyConfig(
            kind="material_shortage", severity=0.55,
            operator_dwell_bias=6.0, cycle_time_mult=1.3,
        ),
    },
    "hidden_defect": {
        "label": "Hidden Defect",
        "default_target": 9,
        "config": AnomalyConfig(
            kind="hidden_defect", severity=0.45,
            torque_bias=5.5, torque_var_mult=1.9,
            temp_bias=5.0, vibration_mult=1.3,
            health_decay_mult=1.4, cycle_time_mult=1.03,
        ),
    },
    "combined_failure": {
        "label": "Combined Failure",
        "default_target": 9,
        "config": AnomalyConfig(
            kind="combined_failure", severity=0.9,
            torque_bias=12.0, torque_var_mult=3.6,
            temp_bias=18.0, vibration_mult=2.4,
            agv_delay_bias=6.0, health_decay_mult=4.5, cycle_time_mult=1.3,
        ),
    },
    "intermittent_fault": {
        "label": "Intermittent Fault",
        "default_target": 22,
        # Addresses the "intermittent and difficult to isolate using data
        # alone" real-world complexity: instead of one smooth ramp, the
        # anomaly flickers on for a short burst then goes fully dormant on
        # a repeating cycle. It's meant to be genuinely harder to catch --
        # only a model watching the *cumulative* propagated risk signal
        # (which decays slowly, not instantly) and the station's health
        # trend (which doesn't fully recover between bursts) will flag it
        # before it eventually causes a real defect, rather than a naive
        # instantaneous "is anything wrong right now" check.
        "config": AnomalyConfig(
            kind="intermittent_fault", severity=0.65,
            torque_bias=9.0, torque_var_mult=2.6,
            temp_bias=8.0, vibration_mult=1.7,
            health_decay_mult=2.0, cycle_time_mult=1.12,
        ),
        "intermittent": True,
        "intermittent_active_ticks": 6,
        "intermittent_dormant_ticks": 11,
    },
}

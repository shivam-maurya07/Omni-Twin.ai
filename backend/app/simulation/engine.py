from __future__ import annotations

import itertools
import logging
import random
from typing import Optional

from app.config import (
    BOTTLENECK_QUEUE_THRESHOLD, NUM_STATIONS, RANDOM_SEED, TICK_SECONDS,
    VEHICLE_SPAWN_EVERY_N_TICKS,
)
from app.ml.predict import dominant_defect_class, predict_batch
from app.ml.features import build_features
from app.simulation.scenarios import SCENARIOS
from app.simulation.telemetry import AMBIENT_TEMP_BY_TYPE, DEFAULT_AMBIENT_TEMP, AnomalyConfig, step_station_physics
from app.simulation.stations import TelemetryPoint
from app.simulation.vehicles import MODELS, Vehicle
from app.twin_state import TwinState
from app.virtual_sensors.virtual_sensor import update_virtual_sensor

log = logging.getLogger("omnitwin.engine")


def _observable_temp(state: TwinState, index: Optional[int]) -> Optional[float]:
    if index is None:
        return None
    st = state.stations[index]
    return st.temperature if st.has_physical_sensor else st.estimated_temperature


class SimulationEngine:
    def __init__(self, state: TwinState, seed: int = RANDOM_SEED):
        self.state = state
        self.rng = random.Random(seed)
        self._vehicle_counter = itertools.count(1042)  # nod to the pitch doc's V-1042 example
        self._recent_alert_keys: dict = {}
        self._prev_queue_snapshot: dict = {}

    # ---------------------------------------------------------------
    def scenario_anomaly_for(self, station_index: int) -> Optional[AnomalyConfig]:
        s = self.state
        if s.active_scenario == "normal" or s.scenario_target != station_index:
            return None
        base_cfg = SCENARIOS[s.active_scenario]["config"]
        if base_cfg is None:
            return None
        elapsed = s.tick - (s.scenario_start_tick if s.scenario_start_tick is not None else s.tick)
        ramp = min(1.0, max(0.0, elapsed / 14.0))
        return AnomalyConfig(
            kind=base_cfg.kind,
            severity=base_cfg.severity * ramp,
            torque_bias=base_cfg.torque_bias * ramp,
            torque_var_mult=1 + (base_cfg.torque_var_mult - 1) * ramp,
            temp_bias=base_cfg.temp_bias * ramp,
            vibration_mult=1 + (base_cfg.vibration_mult - 1) * ramp,
            health_decay_mult=1 + (base_cfg.health_decay_mult - 1) * ramp,
            cycle_time_mult=1 + (base_cfg.cycle_time_mult - 1) * ramp,
            agv_delay_bias=base_cfg.agv_delay_bias * ramp,
            operator_dwell_bias=base_cfg.operator_dwell_bias * ramp,
        )

    # ---------------------------------------------------------------
    def tick(self) -> None:
        s = self.state
        s.tick += 1

        arrivals = s.propagation.step(s.tick)

        for i in range(1, NUM_STATIONS + 1):
            st = s.stations[i]
            st.incoming_risk = min(1.0, st.incoming_risk * 0.55 + arrivals.get(i, 0.0))

            anomaly = self.scenario_anomaly_for(i)
            speed_mult = 0.5 if st.status == "maintenance" else 1.0
            step_station_physics(st, self.rng, anomaly, speed_multiplier=speed_mult)

            if not st.has_physical_sensor:
                up = st.upstream_index()
                down = st.downstream_index()
                update_virtual_sensor(st, _observable_temp(s, up), _observable_temp(s, down))

            if st.local_anomaly > 0.15:
                s.propagation.emit(i, st.local_anomaly, s.tick)

        self._advance_vehicles()
        self._update_predictions()
        self._raise_alerts()

    # ---------------------------------------------------------------
    def _spawn_vehicle_if_due(self) -> None:
        s = self.state
        if s.tick % VEHICLE_SPAWN_EVERY_N_TICKS != 0:
            return
        entry_station = s.stations[1]
        if len(s.queues[1]) >= entry_station.capacity:
            return
        vid = f"V-{next(self._vehicle_counter)}"
        vehicle = Vehicle(vehicle_id=vid, model=self.rng.choice(MODELS), entry_tick=s.tick, current_station=1)
        s.vehicles[vid] = vehicle
        s.queues[1].append(vid)

    def _advance_vehicles(self) -> None:
        s = self.state
        self._spawn_vehicle_if_due()

        for i in range(1, NUM_STATIONS + 1):
            st = s.stations[i]

            if st.current_vehicle is None and s.queues[i] and st.status != "maintenance":
                vid = s.queues[i].pop(0)
                st.current_vehicle = vid
                st.remaining_time = st.cycle_time
                st.status = "running"

            if st.current_vehicle is not None and st.status != "maintenance":
                if st.status != "blocked":
                    st.remaining_time -= TICK_SECONDS * 6.0  # scale sim-seconds per tick
                if st.remaining_time <= 0:
                    vid = st.current_vehicle
                    vehicle = s.vehicles[vid]
                    downstream_idx = st.downstream_index()

                    if downstream_idx is None:
                        vehicle.completed = True
                        vehicle.exit_tick = s.tick
                        vehicle.record_departure(i, s.tick, st.cycle_time, st.defect_probability)
                        st.current_vehicle = None
                        st.status = "idle"
                        s.throughput_completed += 1
                        s.throughput_window.append(s.tick)
                        s.throughput_window = s.throughput_window[-400:]
                    else:
                        ds = s.stations[downstream_idx]
                        if len(s.queues[downstream_idx]) < ds.capacity:
                            s.queues[downstream_idx].append(vid)
                            vehicle.current_station = downstream_idx
                            vehicle.record_departure(i, s.tick, st.cycle_time, st.defect_probability)
                            st.current_vehicle = None
                            st.status = "idle"
                        else:
                            st.status = "blocked"

            if st.status != "maintenance" and st.current_vehicle is None and not s.queues[i]:
                st.status = "idle"

            st.queue_length = len(s.queues[i]) + (1 if st.status == "blocked" else 0)

            if st.current_vehicle is not None:
                v = s.vehicles[st.current_vehicle]
                if st.defect_probability > v.defect_risk:
                    v.defect_risk = st.defect_probability
                    if st.defect_probability > 0.55:
                        v.predicted_defect_class = st.dominant_defect_class
                v.quality_state = (
                    "flagged" if v.defect_risk > 0.6 else "at_risk" if v.defect_risk > 0.3 else "nominal"
                )

    # ---------------------------------------------------------------
    def _update_predictions(self) -> None:
        s = self.state
        prev_queue_snapshot = self._prev_queue_snapshot
        new_snapshot = {}

        feats = []
        for i in range(1, NUM_STATIONS + 1):
            st = s.stations[i]
            down_idx = st.downstream_index()
            ds = s.stations[down_idx] if down_idx else None
            observable_temp = st.temperature if st.has_physical_sensor else st.estimated_temperature

            feat = build_features(
                cycle_time=st.cycle_time, target_cycle_time=st.target_cycle_time,
                queue_length=st.queue_length, prev_queue_length=prev_queue_snapshot.get(i, st.queue_length),
                health=st.health, temperature=observable_temp,
                ambient_temp=AMBIENT_TEMP_BY_TYPE.get(st.type, DEFAULT_AMBIENT_TEMP),
                torque=st.torque, vibration=st.vibration, agv_delay=st.agv_delay,
                operator_dwell=st.operator_dwell, incoming_risk=st.incoming_risk,
                local_anomaly=st.local_anomaly,
                downstream_queue_length=ds.queue_length if ds else None,
                downstream_capacity=ds.capacity if ds else None,
            )
            feats.append(feat)
            new_snapshot[i] = st.queue_length

        predictions = predict_batch(feats)

        for idx_offset, i in enumerate(range(1, NUM_STATIONS + 1)):
            st = s.stations[i]
            feat = feats[idx_offset]
            pred = predictions[idx_offset]
            st.bottleneck_probability = pred["bottleneck_probability"]
            st.defect_probability = pred["defect_probability"]
            if st.defect_probability > 0.4:
                st.dominant_defect_class = dominant_defect_class(feat)

            if st.status == "maintenance":
                st.risk_level = "blue"
            elif st.bottleneck_probability > 0.7 or st.defect_probability > 0.7:
                st.risk_level = "red"
            elif st.bottleneck_probability > 0.45 or st.defect_probability > 0.45:
                st.risk_level = "orange"
            elif st.bottleneck_probability > 0.22 or st.defect_probability > 0.22 or st.incoming_risk > 0.25:
                st.risk_level = "yellow"
            else:
                st.risk_level = "green"

            temp_for_history = st.temperature if st.has_physical_sensor else st.estimated_temperature
            st.history.append(
                TelemetryPoint(
                    tick=s.tick, temperature=round(temp_for_history, 2) if temp_for_history is not None else 0.0,
                    torque=round(st.torque, 2), vibration=round(st.vibration, 3),
                    cycle_time=round(st.cycle_time, 2), queue_length=st.queue_length,
                    health=round(st.health, 3), agv_delay=round(st.agv_delay, 2),
                    operator_dwell=round(st.operator_dwell, 2),
                    defect_probability=round(st.defect_probability, 4),
                    bottleneck_probability=round(st.bottleneck_probability, 4),
                )
            )

        self._prev_queue_snapshot = new_snapshot

    # ---------------------------------------------------------------
    def _cooldown_ok(self, key: str, cooldown_ticks: int = 25) -> bool:
        last = self._recent_alert_keys.get(key)
        if last is not None and self.state.tick - last < cooldown_ticks:
            return False
        self._recent_alert_keys[key] = self.state.tick
        return True

    def _raise_alerts(self) -> None:
        s = self.state
        for i in range(1, NUM_STATIONS + 1):
            st = s.stations[i]
            if st.defect_probability > 0.65 and self._cooldown_ok(f"defect:{i}"):
                s.add_alert(
                    "HIGH", f"{st.sid} defect risk {round(st.defect_probability * 100)}%", i,
                    f"Predicted defect class: {st.dominant_defect_class or 'unclassified'}.",
                )
            if st.bottleneck_probability > 0.65 and self._cooldown_ok(f"bottleneck:{i}"):
                s.add_alert(
                    "HIGH", f"{st.sid} bottleneck risk {round(st.bottleneck_probability * 100)}%", i,
                    f"Queue length {st.queue_length}/{st.capacity}, cycle time {round(st.cycle_time,1)}s.",
                )
            if not st.has_physical_sensor and (st.estimated_confidence or 100) < 78 and self._cooldown_ok(f"vsensor:{i}"):
                s.add_alert(
                    "MEDIUM", f"{st.sid} virtual sensor confidence dropping", i,
                    f"Estimated temperature confidence at {round(st.estimated_confidence,1)}%.",
                )
            if st.incoming_risk > 0.35 and st.bottleneck_probability < 0.4 and self._cooldown_ok(f"incoming:{i}", 20):
                s.add_alert(
                    "LOW", f"Risk signal approaching {st.sid}", i,
                    "Upstream anomaly propagating toward this station.",
                )
            if st.agv_delay > 10 and self._cooldown_ok(f"agv:{i}", 20):
                s.add_alert("MEDIUM", f"AGV delay increasing near {st.sid}", i, f"AGV delay at {round(st.agv_delay,1)}s.")

    # ---------------------------------------------------------------
    def start_scenario(self, name: str, target: Optional[int] = None) -> None:
        s = self.state
        if name not in SCENARIOS:
            raise ValueError(f"Unknown scenario '{name}'")
        s.active_scenario = name
        cfg = SCENARIOS[name]
        s.scenario_target = target or cfg["default_target"]
        s.scenario_start_tick = s.tick
        log.info("Scenario '%s' started targeting station %s at tick %s", name, s.scenario_target, s.tick)

    def reset(self) -> None:
        was_running = self.state.running
        new_state = TwinState()
        new_state.running = was_running
        self.state.__dict__.update(new_state.__dict__)
        self._recent_alert_keys = {}
        self._prev_queue_snapshot = {}

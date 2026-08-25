from __future__ import annotations

import itertools
import logging
import random
from typing import Optional

from app.config import (
    ALERT_AGV_DELAY_THRESHOLD, ALERT_BOTTLENECK_THRESHOLD, ALERT_COOLDOWN_TICKS,
    ALERT_COOLDOWN_TICKS_LOW_PRIORITY, ALERT_DEFECT_THRESHOLD, ALERT_INCOMING_RISK_THRESHOLD,
    ALERT_MANUAL_CHECK_CONFIDENCE_FLOOR, ALERT_VIRTUAL_SENSOR_CONFIDENCE_FLOOR,
    DEFECT_CLASS_DISPLAY_THRESHOLD, INCOMING_RISK_YELLOW_THRESHOLD, NUM_STATIONS, RANDOM_SEED,
    RISK_ORANGE_THRESHOLD, RISK_RED_THRESHOLD, RISK_YELLOW_THRESHOLD, TICK_SECONDS,
    VEHICLE_SPAWN_EVERY_N_TICKS,
)
from app.ml.predict import dominant_defect_class, predict_batch
from app.ml.features import build_features
from app.simulation.manual_checklist import (
    derived_defect_class, derived_defect_probability, is_check_due, perform_automatic_check,
    update_confidence_decay,
)
from app.simulation.scenarios import SCENARIOS
from app.simulation.telemetry import AMBIENT_TEMP_BY_TYPE, DEFAULT_AMBIENT_TEMP, AnomalyConfig, step_station_physics
from app.simulation.stations import TelemetryPoint
from app.simulation.vehicles import MODELS, Vehicle
from app.twin_state import TwinState
from app.virtual_sensors.virtual_sensor import update_virtual_sensor

log = logging.getLogger("omnitwin.engine")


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
        scenario = SCENARIOS[s.active_scenario]
        base_cfg = scenario["config"]
        if base_cfg is None:
            return None
        elapsed = s.tick - (s.scenario_start_tick if s.scenario_start_tick is not None else s.tick)

        if scenario.get("intermittent"):
            active_len = scenario["intermittent_active_ticks"]
            cycle_len = active_len + scenario["intermittent_dormant_ticks"]
            phase = elapsed % cycle_len
            if phase >= active_len:
                return None  # dormant window: no anomaly this tick -- the line looks briefly normal
            ramp = min(1.0, (phase + 1) / 3.0)  # quick ramp within each burst
        else:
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
            # Physics runs for every station regardless of sensor_tier --
            # something physical is always happening, we just don't all
            # ways get to observe it live (see Station.observable_*() and
            # to_public_dict). This also means an anomaly scenario can be
            # injected at a virtual/manual station and still tell a
            # coherent story.
            step_station_physics(st, self.rng, anomaly, speed_multiplier=speed_mult)

            if st.sensor_tier == "virtual":
                up = st.upstream_index()
                down = st.downstream_index()
                up_temp = s.stations[up].observable_temperature() if up else None
                down_temp = s.stations[down].observable_temperature() if down else None
                update_virtual_sensor(st, up_temp, down_temp)

            if st.local_anomaly > 0.15:
                s.propagation.emit(i, st.local_anomaly, s.tick)

        self._advance_vehicles()
        self._update_predictions()
        self._raise_alerts()
        s.evaluate_pending_alerts()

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

            # Note: bottleneck prediction uses the station's hidden physics
            # features (torque/vibration/temperature) even for manual-tier
            # stations -- queue length and cycle time are physically
            # visible to a floor supervisor regardless of instrumentation,
            # so this is a disclosed simplification, not a leak. Defect
            # prediction for manual-tier stations is overridden below to
            # use ONLY the periodic checklist result, since defect
            # attribution genuinely does depend on the sensor signal a
            # manual station doesn't have live.
            feat = build_features(
                cycle_time=st.cycle_time, target_cycle_time=st.target_cycle_time,
                queue_length=st.queue_length, prev_queue_length=prev_queue_snapshot.get(i, st.queue_length),
                health=st.health, temperature=st.temperature,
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

            if st.sensor_tier == "manual":
                if is_check_due(st, s.tick):
                    perform_automatic_check(st, s.tick, pred["defect_probability"])
                update_confidence_decay(st, s.tick)
                fallback_class = dominant_defect_class(feat) if pred["defect_probability"] > DEFECT_CLASS_DISPLAY_THRESHOLD else None
                st.defect_probability = derived_defect_probability(st)
                st.dominant_defect_class = derived_defect_class(st, fallback_class)
            else:
                st.defect_probability = pred["defect_probability"]
                st.dominant_defect_class = (
                    dominant_defect_class(feat) if st.defect_probability > DEFECT_CLASS_DISPLAY_THRESHOLD else None
                )

            if st.status == "maintenance":
                st.risk_level = "blue"
            elif st.bottleneck_probability > RISK_RED_THRESHOLD or st.defect_probability > RISK_RED_THRESHOLD:
                st.risk_level = "red"
            elif st.bottleneck_probability > RISK_ORANGE_THRESHOLD or st.defect_probability > RISK_ORANGE_THRESHOLD:
                st.risk_level = "orange"
            elif (
                st.bottleneck_probability > RISK_YELLOW_THRESHOLD
                or st.defect_probability > RISK_YELLOW_THRESHOLD
                or st.incoming_risk > INCOMING_RISK_YELLOW_THRESHOLD
                # a manual-tier station whose last check is going stale is
                # inherently uncertain, even if the last result was "pass"
                or (st.sensor_tier == "manual" and (st.manual_check_confidence or 100) < ALERT_MANUAL_CHECK_CONFIDENCE_FLOOR)
            ):
                st.risk_level = "yellow"
            else:
                st.risk_level = "green"

            st.history.append(
                TelemetryPoint(
                    tick=s.tick,
                    temperature=st.observable_temperature(),
                    torque=st.observable_torque(),
                    vibration=st.observable_vibration(),
                    cycle_time=round(st.cycle_time, 2), queue_length=st.queue_length,
                    health=round(st.health, 3), agv_delay=round(st.agv_delay, 2),
                    operator_dwell=round(st.operator_dwell, 2),
                    defect_probability=round(st.defect_probability, 4),
                    bottleneck_probability=round(st.bottleneck_probability, 4),
                )
            )

        self._prev_queue_snapshot = new_snapshot

    # ---------------------------------------------------------------
    
    def _cooldown_ok(self, key: str, cooldown_ticks: int = ALERT_COOLDOWN_TICKS) -> bool:
        last = self._recent_alert_keys.get(key)
        if last is not None and self.state.tick - last < cooldown_ticks:
            return False
        self._recent_alert_keys[key] = self.state.tick
        return True

    def _raise_alerts(self) -> None:
        s = self.state
        for i in range(1, NUM_STATIONS + 1):
            st = s.stations[i]
            if st.defect_probability > ALERT_DEFECT_THRESHOLD and self._cooldown_ok(f"defect:{i}"):
                s.add_alert(
                    "HIGH", f"{st.sid} defect risk {round(st.defect_probability * 100)}%", i,
                    f"Predicted defect class: {st.dominant_defect_class or 'unclassified'}.",
                    kind="defect",
                )
            if st.bottleneck_probability > ALERT_BOTTLENECK_THRESHOLD and self._cooldown_ok(f"bottleneck:{i}"):
                s.add_alert(
                    "HIGH", f"{st.sid} bottleneck risk {round(st.bottleneck_probability * 100)}%", i,
                    f"Queue length {st.queue_length}/{st.capacity}, cycle time {round(st.cycle_time,1)}s.",
                    kind="bottleneck",
                )
            if (
                st.sensor_tier == "virtual"
                and (st.estimated_confidence or 100) < ALERT_VIRTUAL_SENSOR_CONFIDENCE_FLOOR
                and self._cooldown_ok(f"vsensor:{i}")
            ):
                s.add_alert(
                    "MEDIUM", f"{st.sid} virtual sensor confidence dropping", i,
                    f"Estimated temperature confidence at {round(st.estimated_confidence,1)}%.",
                )
            if (
                st.sensor_tier == "manual"
                and (st.manual_check_confidence or 100) < ALERT_MANUAL_CHECK_CONFIDENCE_FLOOR
                and self._cooldown_ok(f"manual:{i}")
            ):
                s.add_alert(
                    "MEDIUM", f"{st.sid} checklist overdue", i,
                    f"Last manual check confidence at {round(st.manual_check_confidence,1)}% -- due for a recheck.",
                )
            if (
                st.incoming_risk > ALERT_INCOMING_RISK_THRESHOLD
                and st.bottleneck_probability < 0.4
                and self._cooldown_ok(f"incoming:{i}", ALERT_COOLDOWN_TICKS_LOW_PRIORITY)
            ):
                s.add_alert(
                    "LOW", f"Risk signal approaching {st.sid}", i,
                    "Upstream anomaly propagating toward this station.",
                )
            if st.agv_delay > ALERT_AGV_DELAY_THRESHOLD and self._cooldown_ok(f"agv:{i}", ALERT_COOLDOWN_TICKS_LOW_PRIORITY):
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

        if name == "normal":
            self._heal_line()

    def _heal_line(self) -> None:
        """Restore every station to a clean, healthy baseline without
        touching production stats, tick count, or the intervention log --
        so selecting 'Normal Operation' actually reads as recovered in the
        UI, instead of just suppressing new anomalies on top of whatever
        damage earlier scenarios left behind."""
        for st in self.state.stations.values():
            st.health = 1.0
            st.local_anomaly = 0.0
            st.incoming_risk = 0.0
            st.anomaly_flags = {}
            st.queue_length = 0
            st.agv_delay = 0.0
            st.operator_dwell = 0.0
            if st.status == "blocked":
                st.status = "idle"
        self.state.propagation.in_flight = []

    def reset(self) -> None:
        was_running = self.state.running
        new_state = TwinState()
        new_state.running = was_running
        self.state.__dict__.update(new_state.__dict__)
        self._recent_alert_keys = {}
        self._prev_queue_snapshot = {}

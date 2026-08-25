from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, List, Optional

from app.config import BASE_CYCLE_TIME, MAX_QUEUE_CAPACITY, TELEMETRY_HISTORY_LEN
from app.simulation.graph import LINE_GRAPH, station_id


@dataclass
class TelemetryPoint:
    tick: int
    temperature: Optional[float]
    torque: Optional[float]
    vibration: Optional[float]
    cycle_time: float
    queue_length: int
    health: float
    agv_delay: float
    operator_dwell: float
    defect_probability: float = 0.0
    bottleneck_probability: float = 0.0


@dataclass
class Station:
    index: int  # 1-indexed
    name: str
    type: str
    row: int
    col: int

    # "full"   -> continuously instrumented, all sensor fields observable live
    # "virtual"-> no physical sensor; temperature is reconstructed (see
    #             app/virtual_sensors/virtual_sensor.py); torque/vibration
    #             still observable (this station just lacks the temp probe)
    # "manual" -> no automated sensing at all; only a periodic human
    #             checklist result (see app/simulation/manual_checklist.py)
    sensor_tier: str = "full"

    target_cycle_time: float = BASE_CYCLE_TIME
    cycle_time: float = BASE_CYCLE_TIME
    capacity: int = MAX_QUEUE_CAPACITY

    # process state
    queue_length: int = 0
    current_vehicle: Optional[str] = None
    remaining_time: float = 0.0
    status: str = "idle"  # idle | running | blocked | maintenance
    risk_level: str = "green"  # green | yellow | orange | red | blue

    # sensor readings -- ground truth inside the simulator. Something
    # physical is always happening at every station (even "manual" ones),
    # so these fields always exist internally; what varies by sensor_tier
    # is which of them are exposed to the rest of the system (see
    # to_public_dict and the feature-building call sites).
    temperature: float = 22.0
    torque: float = 100.0
    vibration: float = 0.2
    health: float = 1.0

    # AGV / material feed
    agv_delay: float = 0.0
    operator_dwell: float = 0.0

    # anomaly / propagation
    local_anomaly: float = 0.0     # 0..1, generated locally at this station
    incoming_risk: float = 0.0     # 0..1, arriving from upstream propagation
    anomaly_flags: Dict[str, float] = field(default_factory=dict)

    # model outputs
    defect_probability: float = 0.0
    bottleneck_probability: float = 0.0
    dominant_defect_class: Optional[str] = None

    # virtual-sensor bookkeeping (only used when sensor_tier == "virtual")
    estimated_temperature: Optional[float] = None
    estimated_confidence: Optional[float] = None
    recent_estimates: Deque[float] = field(default_factory=lambda: deque(maxlen=10))

    # manual-checklist bookkeeping (only used when sensor_tier == "manual")
    last_manual_check_tick: Optional[int] = None
    manual_check_result: Optional[str] = None       # "pass" | "flag"
    manual_check_confidence: Optional[float] = None

    history: Deque[TelemetryPoint] = field(
        default_factory=lambda: deque(maxlen=TELEMETRY_HISTORY_LEN)
    )

    @property
    def sid(self) -> str:
        return station_id(self.index)

    @property
    def has_physical_sensor(self) -> bool:
        """Backward-compatible convenience: True only for full-tier
        stations. Prefer checking `sensor_tier` directly in new code."""
        return self.sensor_tier == "full"

    def downstream_index(self) -> Optional[int]:
        succs = list(LINE_GRAPH.successors(self.index))
        return succs[0] if succs else None

    def upstream_index(self) -> Optional[int]:
        preds = list(LINE_GRAPH.predecessors(self.index))
        return preds[0] if preds else None

    def observable_temperature(self) -> Optional[float]:
        if self.sensor_tier == "manual":
            return None
        if self.sensor_tier == "virtual":
            return self.estimated_temperature
        return self.temperature

    def observable_torque(self) -> Optional[float]:
        return None if self.sensor_tier == "manual" else self.torque

    def observable_vibration(self) -> Optional[float]:
        return None if self.sensor_tier == "manual" else self.vibration

    def to_public_dict(self) -> dict:
        """Serialized view sent to the frontend. Hides whatever ground-truth
        signal this station's sensor_tier says shouldn't be observable, so
        the UI never 'cheats' by showing data a real plant wouldn't have."""
        temp = self.observable_temperature()
        torque = self.observable_torque()
        vibration = self.observable_vibration()
        return {
            "id": self.sid,
            "index": self.index,
            "name": self.name,
            "type": self.type,
            "row": self.row,
            "col": self.col,
            "status": self.status,
            "risk_level": self.risk_level,
            "cycle_time": round(self.cycle_time, 2),
            "target_cycle_time": round(self.target_cycle_time, 2),
            "queue_length": self.queue_length,
            "capacity": self.capacity,
            "temperature": round(temp, 2) if temp is not None else None,
            "torque": round(torque, 2) if torque is not None else None,
            "vibration": round(vibration, 3) if vibration is not None else None,
            "health": round(self.health, 3),
            "defect_probability": round(self.defect_probability, 4),
            "bottleneck_probability": round(self.bottleneck_probability, 4),
            "dominant_defect_class": self.dominant_defect_class,
            "sensor_tier": self.sensor_tier,
            "has_physical_sensor": self.has_physical_sensor,
            "estimated_confidence": (
                round(self.estimated_confidence, 1) if self.estimated_confidence is not None else None
            ),
            "manual_check_result": self.manual_check_result,
            "manual_check_confidence": (
                round(self.manual_check_confidence, 1) if self.manual_check_confidence is not None else None
            ),
            "last_manual_check_tick": self.last_manual_check_tick,
            "current_vehicle": self.current_vehicle,
            "incoming_risk": round(self.incoming_risk, 3),
        }

    def history_dict(self) -> List[dict]:
        return [
            {
                "tick": p.tick,
                "temperature": p.temperature,
                "torque": p.torque,
                "vibration": p.vibration,
                "cycle_time": p.cycle_time,
                "queue_length": p.queue_length,
                "health": p.health,
                "defect_probability": p.defect_probability,
                "bottleneck_probability": p.bottleneck_probability,
            }
            for p in self.history
        ]

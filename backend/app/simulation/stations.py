from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, List, Optional

from app.config import BASE_CYCLE_TIME, MAX_QUEUE_CAPACITY, TELEMETRY_HISTORY_LEN
from app.simulation.graph import LINE_GRAPH, station_id


@dataclass
class TelemetryPoint:
    tick: int
    temperature: float
    torque: float
    vibration: float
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
    has_physical_sensor: bool = True

    target_cycle_time: float = BASE_CYCLE_TIME
    cycle_time: float = BASE_CYCLE_TIME
    capacity: int = MAX_QUEUE_CAPACITY

    # process state
    queue_length: int = 0
    current_vehicle: Optional[str] = None
    remaining_time: float = 0.0
    status: str = "idle"  # idle | running | blocked | maintenance
    risk_level: str = "green"  # green | yellow | orange | red | blue

    # sensor readings (ground truth inside the simulator)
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

    # virtual sensor bookkeeping (only used when has_physical_sensor is False)
    estimated_temperature: Optional[float] = None
    estimated_confidence: Optional[float] = None
    recent_estimates: Deque[float] = field(default_factory=lambda: deque(maxlen=10))

    history: Deque[TelemetryPoint] = field(
        default_factory=lambda: deque(maxlen=TELEMETRY_HISTORY_LEN)
    )

    @property
    def sid(self) -> str:
        return station_id(self.index)

    def downstream_index(self) -> Optional[int]:
        succs = list(LINE_GRAPH.successors(self.index))
        return succs[0] if succs else None

    def upstream_index(self) -> Optional[int]:
        preds = list(LINE_GRAPH.predecessors(self.index))
        return preds[0] if preds else None

    def to_public_dict(self) -> dict:
        """Serialized view sent to the frontend. Hides the ground-truth
        temperature for sensorless stations and exposes the virtual-sensor
        estimate instead, so the UI never 'cheats'."""
        observable_temp = (
            self.temperature if self.has_physical_sensor else self.estimated_temperature
        )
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
            "temperature": round(observable_temp, 2) if observable_temp is not None else None,
            "torque": round(self.torque, 2),
            "vibration": round(self.vibration, 3),
            "health": round(self.health, 3),
            "defect_probability": round(self.defect_probability, 4),
            "bottleneck_probability": round(self.bottleneck_probability, 4),
            "dominant_defect_class": self.dominant_defect_class,
            "has_physical_sensor": self.has_physical_sensor,
            "estimated_confidence": (
                round(self.estimated_confidence, 1) if self.estimated_confidence is not None else None
            ),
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

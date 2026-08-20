from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

MODELS = ["Aria EV", "Aria EV Long Range", "Aria Hybrid"]


@dataclass
class Vehicle:
    vehicle_id: str
    model: str
    entry_tick: int
    current_station: Optional[int] = None  # 1-indexed station, None if not yet started / done
    completed: bool = False
    exit_tick: Optional[int] = None

    cycle_history: List[dict] = field(default_factory=list)
    defect_risk: float = 0.0
    predicted_defect_class: Optional[str] = None
    quality_state: str = "nominal"  # nominal | at_risk | flagged

    def record_departure(self, station_index: int, tick: int, cycle_time: float, defect_prob: float):
        self.cycle_history.append(
            {"station": station_index, "tick": tick, "cycle_time": round(cycle_time, 2),
             "defect_probability": round(defect_prob, 4)}
        )
        if defect_prob > self.defect_risk:
            self.defect_risk = defect_prob

    def to_public_dict(self) -> dict:
        return {
            "vehicle_id": self.vehicle_id,
            "model": self.model,
            "entry_tick": self.entry_tick,
            "current_station": self.current_station,
            "completed": self.completed,
            "exit_tick": self.exit_tick,
            "defect_risk": round(self.defect_risk, 4),
            "predicted_defect_class": self.predicted_defect_class,
            "quality_state": self.quality_state,
            "stations_visited": len(self.cycle_history),
        }

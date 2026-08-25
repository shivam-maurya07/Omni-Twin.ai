from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class ScenarioRequest(BaseModel):
    scenario: str
    target_station: Optional[int] = None


class InterventionApplyRequest(BaseModel):
    action: str
    target_station: int
    intervention_id: Optional[int] = None  # link back to the recommendation shown in the UI


class CounterfactualRequest(BaseModel):
    question: str
    target_station: int
    horizon_ticks: int = 15


class SimSpeedRequest(BaseModel):
    speed: float = 1.0  # 1x, 2x, 5x


class ManualCheckRequest(BaseModel):
    result: str  # "pass" | "flag"

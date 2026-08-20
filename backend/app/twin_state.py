from __future__ import annotations

import itertools
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.config import NUM_STATIONS, SENSORLESS_STATION_IDS
from app.simulation.graph import LINE_GRAPH
from app.simulation.propagation import PropagationEngine
from app.simulation.stations import Station
from app.simulation.vehicles import Vehicle


@dataclass
class Alert:
    id: int
    severity: str  # LOW | MEDIUM | HIGH
    title: str
    station: Optional[int]
    tick: int
    message: str
    resolved: bool = False

    def to_dict(self):
        return {
            "id": self.id, "severity": self.severity, "title": self.title,
            "station": f"S{self.station:02d}" if self.station else None,
            "tick": self.tick, "message": self.message, "resolved": self.resolved,
        }


@dataclass
class InterventionRecord:
    id: int
    action: str
    target: int
    tick: int
    description: str
    before: dict
    after: Optional[dict] = None

    def to_dict(self):
        return {
            "id": self.id, "action": self.action, "target": f"S{self.target:02d}",
            "tick": self.tick, "description": self.description,
            "before": self.before, "after": self.after,
        }


class TwinState:
    """Single source of truth for the whole simulation. Owned exclusively
    by SimulationEngine; the API layer only reads from it (except for the
    two mutation entry points: apply_scenario / apply_intervention, which
    are still executed inside the engine's tick lock)."""

    def __init__(self):
        node_meta = {i: LINE_GRAPH.nodes[i] for i in LINE_GRAPH.nodes}
        self.stations: Dict[int, Station] = {
            i: Station(
                index=i, name=node_meta[i]["name"], type=node_meta[i]["type"],
                row=node_meta[i]["row"], col=node_meta[i]["col"],
                has_physical_sensor=i not in SENSORLESS_STATION_IDS,
            )
            for i in range(1, NUM_STATIONS + 1)
        }
        self.queues: Dict[int, List[str]] = {i: [] for i in range(1, NUM_STATIONS + 1)}
        self.vehicles: Dict[str, Vehicle] = {}
        self.propagation = PropagationEngine()

        self.tick: int = 0
        self.started_at = time.time()
        self.running = False

        self.active_scenario: str = "normal"
        self.scenario_target: Optional[int] = None
        self.scenario_start_tick: Optional[int] = None

        self.alerts: List[Alert] = []
        self._alert_id_counter = itertools.count(1)

        self.interventions: List[InterventionRecord] = []
        self._intervention_id_counter = itertools.count(1)

        self.throughput_completed = 0
        self.throughput_window: List[float] = []  # completion timestamps (ticks)

        self.demo_mode_active = False
        self.demo_step_index = 0
        self.demo_log: List[str] = []

    # ---- helpers -------------------------------------------------------
    def next_alert_id(self) -> int:
        return next(self._alert_id_counter)

    def next_intervention_id(self) -> int:
        return next(self._intervention_id_counter)

    def add_alert(self, severity: str, title: str, station: Optional[int], message: str) -> Alert:
        alert = Alert(
            id=self.next_alert_id(), severity=severity, title=title,
            station=station, tick=self.tick, message=message,
        )
        self.alerts.append(alert)
        self.alerts = self.alerts[-60:]
        return alert

    def active_alerts(self) -> List[Alert]:
        return [a for a in self.alerts if not a.resolved][-25:]

    def snapshot(self) -> dict:
        active_vehicles = [v.to_public_dict() for v in self.vehicles.values() if not v.completed]
        interventions_out = []
        for i in self.interventions[-15:]:
            d = i.to_dict()
            st = self.stations.get(i.target)
            if st is not None:
                d["after"] = {
                    "bottleneck_probability": st.bottleneck_probability,
                    "defect_probability": st.defect_probability,
                }
            interventions_out.append(d)
        return {
            "tick": self.tick,
            "running": self.running,
            "active_scenario": self.active_scenario,
            "scenario_target": f"S{self.scenario_target:02d}" if self.scenario_target else None,
            "stations": [s.to_public_dict() for s in self.stations.values()],
            "vehicles": active_vehicles,
            "vehicle_count": len(active_vehicles),
            "throughput_completed": self.throughput_completed,
            "throughput_rate": self.throughput_rate(),
            "alerts": [a.to_dict() for a in self.active_alerts()],
            "interventions": interventions_out,
            "demo_mode_active": self.demo_mode_active,
            "demo_step_index": self.demo_step_index,
            "demo_log": self.demo_log[-12:],
        }

    def throughput_rate(self) -> float:
        """Completed vehicles per 100 ticks, over a rolling window."""
        cutoff = self.tick - 200
        recent = [t for t in self.throughput_window if t >= cutoff]
        if not recent:
            return 0.0
        span = max(1, self.tick - min(recent))
        return round(len(recent) / span * 100, 2)

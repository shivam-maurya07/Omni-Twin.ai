from __future__ import annotations

import itertools
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.config import (
    ALERT_CONFIRMED_RISK_FLOOR, ALERT_EVAL_HORIZON_TICKS, MANUAL_CHECKLIST_STATION_IDS,
    NUM_STATIONS, VIRTUAL_SENSOR_STATION_IDS,
)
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
    kind: str = "generic"          # e.g. "defect", "bottleneck" -- used for outcome evaluation
    resolved: bool = False
    outcome: Optional[str] = None  # None (pending) | "confirmed" | "false_alarm"
    intervention_applied: bool = False

    def to_dict(self):
        return {
            "id": self.id, "severity": self.severity, "title": self.title,
            "station": f"S{self.station:02d}" if self.station else None,
            "tick": self.tick, "message": self.message, "resolved": self.resolved,
            "outcome": self.outcome,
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


def _sensor_tier_for(index: int) -> str:
    if index in MANUAL_CHECKLIST_STATION_IDS:
        return "manual"
    if index in VIRTUAL_SENSOR_STATION_IDS:
        return "virtual"
    return "full"


class TwinState:
    """Single source of truth for the whole simulation. Owned exclusively
    by SimulationEngine; the API layer only reads from it (except for the
    mutation entry points: apply_scenario / apply_intervention / manual
    check submission / maintenance-window toggle, which are still executed
    inside the engine's tick lock)."""

    def __init__(self):
        node_meta = {i: LINE_GRAPH.nodes[i] for i in LINE_GRAPH.nodes}
        self.stations: Dict[int, Station] = {
            i: Station(
                index=i, name=node_meta[i]["name"], type=node_meta[i]["type"],
                row=node_meta[i]["row"], col=node_meta[i]["col"],
                sensor_tier=_sensor_tier_for(i),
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
        self._alert_eval_queue: List[int] = []  # alert ids awaiting outcome evaluation

        self.interventions: List[InterventionRecord] = []
        self._intervention_id_counter = itertools.count(1)

        self.throughput_completed = 0
        self.throughput_window: List[float] = []  # completion timestamps (ticks)

        self.demo_mode_active = False
        self.demo_step_index = 0
        self.demo_log: List[str] = []
        self.demo_awaiting_manual_apply = False
        self.demo_awaiting_target: Optional[int] = None
        self.demo_awaiting_action: Optional[str] = None
        self.demo_awaiting_worst: Optional[int] = None
        self.demo_awaiting_worst_prob: Optional[float] = None

        # Real plants only permit PLC/tooling changes during scheduled,
        # infrequent maintenance windows -- modeled as a simple togglable
        # flag rather than always-on. See app.config.MAINTENANCE_WINDOW_REQUIRED_ACTIONS
        # and app.interventions.intervention_engine.requires_maintenance_window.
        self.maintenance_window_open: bool = False

    # ---- helpers -------------------------------------------------------
    def next_alert_id(self) -> int:
        return next(self._alert_id_counter)

    def next_intervention_id(self) -> int:
        return next(self._intervention_id_counter)

    def add_alert(self, severity: str, title: str, station: Optional[int], message: str, kind: str = "generic") -> Alert:
        alert = Alert(
            id=self.next_alert_id(), severity=severity, title=title,
            station=station, tick=self.tick, message=message, kind=kind,
        )
        self.alerts.append(alert)
        self.alerts = self.alerts[-120:]
        if kind in ("defect", "bottleneck") and station is not None:
            self._alert_eval_queue.append(alert.id)
        return alert

    def active_alerts(self) -> List[Alert]:
        return [a for a in self.alerts if not a.resolved][-25:]

    def record_intervention_for_alerts(self, target_station: int) -> None:
        """Mark any pending (un-evaluated) alerts on this station as having
        had an intervention applied -- used by the outcome evaluator to
        distinguish 'risk fell because we fixed it' from 'risk fell on its
        own and the alert was noise'."""
        for a in self.alerts:
            if a.station == target_station and a.outcome is None:
                a.intervention_applied = True

    def evaluate_pending_alerts(self) -> None:
        """Called once per tick. Any alert old enough (>= ALERT_EVAL_HORIZON_TICKS)
        gets scored CONFIRMED or FALSE_ALARM based on whether the risk that
        triggered it is still elevated now, or an intervention was applied
        in response. This is the "validation and trust" mechanism -- see
        GET /api/alerts/trust for the aggregate precision it produces."""
        still_pending = []
        for alert_id in self._alert_eval_queue:
            alert = next((a for a in self.alerts if a.id == alert_id), None)
            if alert is None:
                continue  # aged out of the ring buffer before we could evaluate it
            if self.tick - alert.tick < ALERT_EVAL_HORIZON_TICKS:
                still_pending.append(alert_id)
                continue
            st = self.stations.get(alert.station) if alert.station else None
            if st is None:
                continue
            current_risk = st.defect_probability if alert.kind == "defect" else st.bottleneck_probability
            if alert.intervention_applied or current_risk >= ALERT_CONFIRMED_RISK_FLOOR:
                alert.outcome = "confirmed"
            else:
                alert.outcome = "false_alarm"
        self._alert_eval_queue = still_pending

    def alert_trust_summary(self) -> dict:
        evaluated = [a for a in self.alerts if a.outcome is not None]
        confirmed = sum(1 for a in evaluated if a.outcome == "confirmed")
        false_alarm = sum(1 for a in evaluated if a.outcome == "false_alarm")
        pending = sum(1 for a in self.alerts if a.outcome is None)
        total_evaluated = confirmed + false_alarm
        precision = round(confirmed / total_evaluated, 3) if total_evaluated else None
        return {
            "confirmed": confirmed, "false_alarm": false_alarm, "pending": pending,
            "precision": precision,
            "note": (
                "precision = confirmed / (confirmed + false_alarm) over alerts old enough to "
                "have been resolved one way or the other; null until enough alerts have aged out"
            ),
        }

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
            "maintenance_window_open": self.maintenance_window_open,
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

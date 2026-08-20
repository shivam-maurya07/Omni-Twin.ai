"""
Propagation engine.

Every tick, any station with a meaningful local_anomaly pushes a decayed,
delayed "risk packet" onto its downstream neighbour. Packets are queued
with an arrival tick, so:

  * physically, a slow-forming anomaly at station N shows up as elevated
    `incoming_risk` (and therefore elevated queue-growth pressure) at
    station N+1 a few ticks later, then N+2, etc. -- this is the actual
    cascading effect the UI visualizes.
  * predictively, because the packets already sitting in the queue are
    known to the twin (we generated them), the prediction endpoint can
    look PROPAGATION_LOOKAHEAD_TICKS into that queue and report elevated
    risk at a downstream station *before* the packet has physically
    arrived. This is what lets the system say "Station 14 risk rising"
    while Station 14's own sensors still look normal.

This is intentionally a transparent, inspectable simulation of cascading
risk -- not a trained graph neural network. See README.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, List

from app.config import PROPAGATION_DECAY, PROPAGATION_HOP_DELAY_TICKS, PROPAGATION_LOOKAHEAD_TICKS
from app.simulation.graph import LINE_GRAPH


@dataclass
class RiskPacket:
    origin: int
    magnitude: float
    arrival_tick: int
    hops_remaining: int


class PropagationEngine:
    def __init__(self):
        self.in_flight: List[RiskPacket] = []

    def emit(self, station_index: int, magnitude: float, current_tick: int, max_hops: int = 5):
        if magnitude <= 0.05:
            return
        succs = list(LINE_GRAPH.successors(station_index))
        if not succs:
            return
        self.in_flight.append(
            RiskPacket(
                origin=station_index,
                magnitude=magnitude,
                arrival_tick=current_tick + PROPAGATION_HOP_DELAY_TICKS,
                hops_remaining=max_hops,
            )
        )

    def step(self, current_tick: int) -> Dict[int, float]:
        """Deliver any packets due this tick, re-emit decayed continuations
        downstream, and return {station_index: incoming_risk} for this tick."""
        arrivals: Dict[int, float] = defaultdict(float)
        still_in_flight: List[RiskPacket] = []
        for pkt in self.in_flight:
            if pkt.arrival_tick <= current_tick:
                succs = list(LINE_GRAPH.successors(pkt.origin))
                if not succs:
                    continue
                target = succs[0]
                arrivals[target] += pkt.magnitude
                if pkt.hops_remaining > 1 and pkt.magnitude * PROPAGATION_DECAY > 0.04:
                    still_in_flight.append(
                        RiskPacket(
                            origin=target,
                            magnitude=pkt.magnitude * PROPAGATION_DECAY,
                            arrival_tick=current_tick + PROPAGATION_HOP_DELAY_TICKS,
                            hops_remaining=pkt.hops_remaining - 1,
                        )
                    )
            else:
                still_in_flight.append(pkt)
        self.in_flight = still_in_flight
        return arrivals

    def lookahead_risk(self, station_index: int, current_tick: int) -> float:
        """Sum of magnitude of packets predicted to arrive at this station
        within the lookahead window -- used by the prediction endpoint to
        report risk *before* it physically lands."""
        total = 0.0
        for pkt in self.in_flight:
            succs = list(LINE_GRAPH.successors(pkt.origin))
            target = succs[0] if succs else None
            if target == station_index and pkt.arrival_tick - current_tick <= PROPAGATION_LOOKAHEAD_TICKS:
                total += pkt.magnitude
        return min(total, 1.0)

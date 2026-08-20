"""
Physics-Informed Virtual Sensor (prototype implementation).

For stations flagged `has_physical_sensor = False`, the simulator still
generates a ground-truth temperature internally (it has to -- something
physical is happening on that station), but that ground truth is never
exposed to the rest of the system. Instead this module reconstructs an
estimate from a simplified thermal-balance recurrence driven only by
information the twin is allowed to see:

    estimate[t] = estimate[t-1]
                  + heat_generation(cycle_load, torque)
                  - heat_dissipation(estimate[t-1], neighbour_avg)
                  + process_noise

Confidence is derived from the self-consistency (rolling volatility) of
the estimate stream, not from a peek at the hidden ground truth -- a real
plant could compute the same confidence signal without ever having a
sensor at this station.

This is explicitly labelled in the UI as an ESTIMATE, not a measurement.
It is a lightweight stand-in for the physics-informed neural network
(PINN) concept from the research proposal, sized for a laptop CPU demo.
"""
from __future__ import annotations

import statistics
from typing import Optional

from app.simulation.stations import Station

AMBIENT = 24.0


def estimate_temperature(
    station: Station,
    upstream_temp: Optional[float],
    downstream_temp: Optional[float],
) -> float:
    prev = station.estimated_temperature if station.estimated_temperature is not None else AMBIENT

    neighbour_vals = [t for t in (upstream_temp, downstream_temp) if t is not None]
    neighbour_avg = sum(neighbour_vals) / len(neighbour_vals) if neighbour_vals else AMBIENT

    # heat generated is proportional to how hard the station is working:
    # torque deviation from nominal + inverse of cycle-time headroom
    torque_load = abs(station.torque - 100.0) / 100.0
    cycle_load = max(0.0, (station.cycle_time - station.target_cycle_time)) / max(station.target_cycle_time, 1.0)
    heat_generation = 0.9 * torque_load + 0.6 * cycle_load

    # dissipation pulls the estimate toward the neighbourhood average
    dissipation = 0.22 * (prev - neighbour_avg)

    noise = 0.0  # deterministic estimate; the simulator's own noise already
                 # flows in through torque/cycle_time
    new_estimate = prev + heat_generation * 3.0 - dissipation + noise
    new_estimate = max(AMBIENT - 2, min(120.0, new_estimate))
    return new_estimate


def update_virtual_sensor(station: Station, upstream_temp: Optional[float], downstream_temp: Optional[float]) -> None:
    est = estimate_temperature(station, upstream_temp, downstream_temp)
    station.estimated_temperature = est
    station.recent_estimates.append(est)

    if len(station.recent_estimates) >= 3:
        volatility = statistics.pstdev(station.recent_estimates)
    else:
        volatility = 0.0
    confidence = 99.0 - min(29.0, volatility * 6.0)
    station.estimated_confidence = max(60.0, confidence)

"""
Manual checklist stations.

Some stations in a real plant have no automated instrumentation at all --
a person walks up on a fixed cadence, performs a visual or manual check,
and logs a pass/fail result. This module is the prototype's stand-in for
that workflow, addressing the brief's "some stations rely entirely on
manual checklists" and "handling data gaps ... via operator inputs".

Design notes (so the simplification is explicit, not accidental):

* The underlying physical process at a manual-tier station still runs in
  the simulator (see step_station_physics) -- something is still
  happening there, we just don't have a live feed of it. That hidden
  physics is what the periodic check "observes".
* At check time, the result is derived from the trained defect model's
  own prediction for that station (a good human inspector correlates
  with the same underlying signal a sensor-based model would use --
  this lets a manual-tier station demonstrate the same "predicted before
  it happens" story on the rare occasions the check catches it building).
* Between checks, the last result is held frozen and its confidence
  decays the longer it's been since a human actually looked --
  surfaced in the UI so nobody mistakes a stale "pass" for a live
  all-clear.
* An operator can also submit a checklist result directly at any time
  (POST /api/manual-check/{station_id}), overriding the automatic
  cadence -- this is the literal "operator input" data-gap workaround
  the brief calls out.
"""
from __future__ import annotations

from typing import Optional

from app.config import (
    MANUAL_CHECK_CONFIDENCE_FLOOR, MANUAL_CHECK_CONFIDENCE_FRESH,
    MANUAL_CHECK_INTERVAL_TICKS,
)
from app.simulation.stations import Station


def is_check_due(station: Station, tick: int) -> bool:
    if station.last_manual_check_tick is None:
        return True
    return (tick - station.last_manual_check_tick) >= MANUAL_CHECK_INTERVAL_TICKS


def record_manual_check(station: Station, tick: int, result: str) -> None:
    """Log a checklist result (from an automatic cadence check or a real
    operator submission via the API). `result` must be 'pass' or 'flag'."""
    if result not in ("pass", "flag"):
        raise ValueError("manual check result must be 'pass' or 'flag'")
    station.manual_check_result = result
    station.last_manual_check_tick = tick
    station.manual_check_confidence = MANUAL_CHECK_CONFIDENCE_FRESH


def perform_automatic_check(station: Station, tick: int, model_defect_probability: float) -> None:
    """Cadence-driven check performed by the tick loop, using the trained
    model's own defect-risk estimate (computed from this station's hidden
    physics) as the "ground truth" a human inspector is implicitly
    checking against."""
    result = "flag" if model_defect_probability > 0.5 else "pass"
    record_manual_check(station, tick, result)


def update_confidence_decay(station: Station, tick: int) -> None:
    """Confidence in the last known result decays the longer it's been
    since anyone actually looked -- this is what lets the UI distinguish
    a fresh 'pass' from a stale one that's due for a recheck."""
    if station.last_manual_check_tick is None:
        station.manual_check_confidence = MANUAL_CHECK_CONFIDENCE_FLOOR
        return
    ticks_since = tick - station.last_manual_check_tick
    decay_fraction = min(1.0, ticks_since / (MANUAL_CHECK_INTERVAL_TICKS * 2))
    station.manual_check_confidence = (
        MANUAL_CHECK_CONFIDENCE_FRESH
        - decay_fraction * (MANUAL_CHECK_CONFIDENCE_FRESH - MANUAL_CHECK_CONFIDENCE_FLOOR)
    )


def derived_defect_probability(station: Station) -> float:
    """The defect-risk number a manual-tier station reports downstream
    (to vehicles, alerts, etc.) -- driven entirely by the last checklist
    result, never by a live model score, since there is no live signal."""
    if station.manual_check_result == "flag":
        return 0.85
    return 0.05


def derived_defect_class(station: Station, fallback: Optional[str]) -> Optional[str]:
    if station.manual_check_result != "flag":
        return None
    return fallback or "Flagged at manual inspection"

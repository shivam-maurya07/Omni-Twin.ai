"""
DEMO MODE.

Runs the exact story from the pitch doc end-to-end, driving the *live*
engine (same code path a human clicking buttons would trigger) so the
signature demo is not a separate scripted animation:

    Normal factory
      -> inject Station 9 torque drift
      -> propagation becomes visible
      -> a downstream station's defect risk crosses threshold
      -> SHAP explanation is computed for it
      -> interventions are ranked
      -> the top one is applied for real
      -> risk visibly recovers

Speed is controlled by the demo's own polling interval, independent of
the main tick loop (which always runs at TICK_SECONDS).
"""
from __future__ import annotations

import asyncio
import logging

from app.causal.causal_engine import CAUSAL_DAG  # noqa: F401 (kept importable for API reuse)
from app.explainability.shap_explain import explain
from app.interventions.intervention_engine import apply_intervention, rank_interventions
from app.ml.predict import get_defect_bundle
from app.simulation.graph import downstream_of
from app.simulation.telemetry import AMBIENT_TEMP_BY_TYPE, DEFAULT_AMBIENT_TEMP

log = logging.getLogger("omnitwin.demo")


def _ambient_for(station) -> float:
    return AMBIENT_TEMP_BY_TYPE.get(station.type, DEFAULT_AMBIENT_TEMP)


async def run_signature_demo(runtime_module) -> None:
    state = runtime_module.twin_state
    engine = runtime_module.engine
    manager = runtime_module.manager
    lock = runtime_module.state_lock

    async def log_step(msg: str, step: int):
        async with lock:
            state.demo_step_index = step
            state.demo_log.append(msg)
        await manager.broadcast({"type": "demo_log", "message": msg, "step": step})
        log.info("[demo] %s", msg)

    async with lock:
        engine.reset()
        state.running = True
        state.demo_mode_active = True
        state.demo_log = []

    await log_step("Signature demo started. Line running normally.", 0)
    await asyncio.sleep(6)

    target = 9
    async with lock:
        engine.start_scenario("torque_drift", target=target)
    await log_step(f"Injected torque drift at S{target:02d}.", 1)
    await asyncio.sleep(10)

    await log_step("Anomaly is propagating downstream through the graph...", 2)
    await asyncio.sleep(8)

    # find the highest-risk downstream station to spotlight
    async with lock:
        candidates = [target] + [i for _, i in downstream_of(target, max_hops=6)]
        candidates = [i for i in candidates if i in state.stations]
        worst = max(candidates, key=lambda i: state.stations[i].defect_probability)
        worst_station = state.stations[worst]
        worst_prob = worst_station.defect_probability
        worst_class = worst_station.dominant_defect_class or "Unclassified defect"

    await log_step(
        f"S{worst:02d} predicted defect risk {round(worst_prob * 100)}% ({worst_class}) -- before physical failure.",
        3,
    )
    await asyncio.sleep(3)

    async with lock:
        down_idx = worst_station.downstream_index()
        ds = state.stations[down_idx] if down_idx else None
        from app.ml.features import build_features
        feat = build_features(
            cycle_time=worst_station.cycle_time, target_cycle_time=worst_station.target_cycle_time,
            queue_length=worst_station.queue_length, prev_queue_length=worst_station.queue_length,
            health=worst_station.health, temperature=worst_station.temperature,
            ambient_temp=_ambient_for(worst_station),
            torque=worst_station.torque, vibration=worst_station.vibration, agv_delay=worst_station.agv_delay,
            operator_dwell=worst_station.operator_dwell, incoming_risk=worst_station.incoming_risk,
            local_anomaly=worst_station.local_anomaly,
            downstream_queue_length=ds.queue_length if ds else None,
            downstream_capacity=ds.capacity if ds else None,
        )
        explanation = explain(get_defect_bundle(), feat)
    top = explanation["top_factors"][0] if explanation["top_factors"] else None
    if top:
        await log_step(f"Top contributing factor: {top['label']} ({top['contribution_pct']}%).", 4)
    await asyncio.sleep(4)

    async with lock:
        ranked = rank_interventions(state.stations, state.propagation, target_station=target, n_rollouts=3)
        # Prefer a root-cause fix (replace/inspect) for the signature demo's
        # narrative -- these are also the actions that resolve the injected
        # scenario itself (see apply_intervention below), giving a clean
        # detect -> ... -> recover arc. The full ranked list is still shown.
        best = next((c for c in ranked if c.action == "REPLACE_TOOL"), ranked[0])

    ranked_summary = ", ".join(f"{c.action} ({c.confidence}%)" for c in ranked[:3])
    await log_step(f"Ranked candidates: {ranked_summary}", 5)
    await asyncio.sleep(2)
    await log_step(
        f"Recommending: {best.description} (confidence {best.confidence}%). "
        f"Go to S{best.target:02d} -> Fix It to apply it live.", 5,
    )

    async with lock:
        state.demo_mode_active = False
        state.demo_awaiting_manual_apply = True
        state.demo_awaiting_target = best.target
        state.demo_awaiting_action = best.action
        state.demo_awaiting_worst = worst
        state.demo_awaiting_worst_prob = worst_prob


async def finish_demo_after_manual_apply(runtime_module) -> None:
    """Called after a manual Fix-It apply matches what the demo was
    waiting for -- advances the stepper the rest of the way and logs the
    recovery line, so the demo card reflects a manually-applied fix."""
    state = runtime_module.twin_state
    manager = runtime_module.manager
    lock = runtime_module.state_lock

    async with lock:
        worst = state.demo_awaiting_worst
        worst_prob = state.demo_awaiting_worst_prob
    if worst is None:
        return

    await asyncio.sleep(10)

    async with lock:
        after_station = state.stations[worst]
        msg = (
            f"Recovery: S{worst:02d} defect risk now {round(after_station.defect_probability * 100)}% "
            f"(was {round(worst_prob * 100)}%)."
        )
        state.demo_log.append(msg)
        state.demo_step_index = 7
    await manager.broadcast({"type": "demo_log", "message": msg, "step": 7})

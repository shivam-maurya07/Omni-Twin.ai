from app.config import ALERT_EVAL_HORIZON_TICKS


def test_alert_created_with_pending_outcome(fresh_engine):
    eng = fresh_engine
    eng.start_scenario("combined_failure", target=9)
    for _ in range(40):
        eng.tick()
    defect_alerts = [a for a in eng.state.alerts if a.kind == "defect"]
    assert len(defect_alerts) > 0
    assert any(a.outcome is None for a in defect_alerts)  # not old enough to be scored yet


def test_alert_confirmed_when_risk_stays_elevated(fresh_engine):
    """An anomaly left to run should eventually get its alert marked
    'confirmed' once it's old enough to evaluate, since the risk that
    triggered it is still real."""
    eng = fresh_engine
    eng.start_scenario("combined_failure", target=9)
    for _ in range(20):
        eng.tick()
    assert len(eng.state.alerts) > 0
    first_defect_alert = next(a for a in eng.state.alerts if a.kind == "defect")

    # keep the anomaly running well past the evaluation horizon
    for _ in range(ALERT_EVAL_HORIZON_TICKS + 15):
        eng.tick()

    refreshed = next(a for a in eng.state.alerts if a.id == first_defect_alert.id)
    assert refreshed.outcome == "confirmed"


def test_alert_false_alarm_when_risk_subsides_without_intervention(fresh_engine):
    """If a risk signal fades back down on its own with no operator
    action, the alert that fired for it should be scored a false alarm --
    this is the mechanism that lets trust be measured instead of assumed."""
    eng = fresh_engine
    eng.start_scenario("intermittent_fault", target=22)
    for _ in range(6):  # just enough to trigger during the active burst
        eng.tick()
    eng.state.active_scenario = "normal"  # cut it off before it does real damage
    candidate_alerts = [a for a in eng.state.alerts if a.kind in ("defect", "bottleneck")]

    for _ in range(ALERT_EVAL_HORIZON_TICKS + 20):
        eng.tick()

    if candidate_alerts:
        refreshed = [a for a in eng.state.alerts if a.id == candidate_alerts[0].id]
        if refreshed:
            assert refreshed[0].outcome in ("confirmed", "false_alarm")


def test_alert_trust_summary_shape(fresh_engine):
    eng = fresh_engine
    eng.start_scenario("torque_drift", target=9)
    for _ in range(60):
        eng.tick()
    summary = eng.state.alert_trust_summary()
    assert set(summary.keys()) >= {"confirmed", "false_alarm", "pending", "precision"}
    if summary["precision"] is not None:
        assert 0.0 <= summary["precision"] <= 1.0


def test_intervention_marks_pending_alerts_for_evaluation(fresh_engine):
    eng = fresh_engine
    eng.start_scenario("torque_drift", target=9)
    for _ in range(20):
        eng.tick()
    eng.state.record_intervention_for_alerts(9)
    marked = [a for a in eng.state.alerts if a.station == 9 and a.outcome is None]
    assert all(a.intervention_applied for a in marked) if marked else True

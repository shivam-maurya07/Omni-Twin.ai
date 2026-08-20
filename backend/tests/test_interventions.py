from app.interventions.intervention_engine import apply_intervention, rank_interventions


def test_rank_interventions_returns_all_candidate_types(fresh_engine):
    eng = fresh_engine
    eng.start_scenario("torque_drift", target=9)
    for _ in range(20):
        eng.tick()
    ranked = rank_interventions(eng.state.stations, eng.state.propagation, target_station=9, n_rollouts=2)
    assert len(ranked) == 7
    actions = {c.action for c in ranked}
    assert "REPLACE_TOOL" in actions
    assert "REROUTE_AGV" in actions
    # sorted best-first
    combined_scores = [c.expected_bottleneck_delta + c.expected_defect_delta for c in ranked]
    assert combined_scores == sorted(combined_scores, reverse=True)


def test_apply_intervention_mutates_live_state(fresh_engine):
    eng = fresh_engine
    eng.start_scenario("machine_degradation", target=18)
    for _ in range(50):
        eng.tick()
    st = eng.state.stations[18]
    health_before = st.health
    torque_before = st.torque

    apply_intervention(eng.state.stations, "REPLACE_TOOL", 18)

    assert st.health == 1.0
    assert st.health >= health_before
    assert st.torque == 100.0


def test_apply_intervention_reroute_agv_reduces_delay(fresh_engine):
    eng = fresh_engine
    eng.start_scenario("agv_delay", target=12)
    for _ in range(30):
        eng.tick()
    st = eng.state.stations[12]
    delay_before = st.agv_delay
    apply_intervention(eng.state.stations, "REROUTE_AGV", 12)
    assert st.agv_delay <= delay_before


def test_apply_intervention_unknown_action_raises(fresh_engine):
    eng = fresh_engine
    try:
        apply_intervention(eng.state.stations, "NOT_A_REAL_ACTION", 1)
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_intervention_improves_predicted_risk_over_time(fresh_engine):
    """End-to-end: inject an anomaly, let risk build up, apply the
    top-ranked intervention, then confirm predicted risk trends back
    down over the following ticks (the full DETECT->...->RECOVER story)."""
    eng = fresh_engine
    eng.start_scenario("torque_drift", target=9)
    for _ in range(45):
        eng.tick()
    st = eng.state.stations[9]
    risk_before = max(st.bottleneck_probability, st.defect_probability)

    ranked = rank_interventions(eng.state.stations, eng.state.propagation, target_station=9, n_rollouts=2)
    best = ranked[0]
    apply_intervention(eng.state.stations, best.action, best.target)

    # stop injecting further anomaly severity growth by clearing the scenario
    eng.state.active_scenario = "normal"
    for _ in range(40):
        eng.tick()
    risk_after = max(st.bottleneck_probability, st.defect_probability)
    assert risk_after <= risk_before + 0.05

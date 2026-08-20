def test_predictions_are_probabilities(fresh_engine):
    eng = fresh_engine
    for _ in range(20):
        eng.tick()
    for st in eng.state.stations.values():
        assert 0.0 <= st.bottleneck_probability <= 1.0
        assert 0.0 <= st.defect_probability <= 1.0


def test_anomaly_raises_predicted_risk_before_queue_saturates(fresh_engine):
    eng = fresh_engine
    eng.start_scenario("torque_drift", target=9)
    for _ in range(35):
        eng.tick()
    st = eng.state.stations[9]
    # risk should already be meaningfully elevated well before the queue
    # threshold used for the *label* is even reached
    assert st.defect_probability > 0.05 or st.bottleneck_probability > 0.05


def test_dominant_defect_class_is_set_when_risk_elevated(fresh_engine):
    eng = fresh_engine
    eng.start_scenario("combined_failure", target=9)
    for _ in range(60):
        eng.tick()
    st = eng.state.stations[9]
    if st.defect_probability > 0.4:
        assert st.dominant_defect_class is not None

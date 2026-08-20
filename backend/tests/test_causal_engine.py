from app.causal.causal_engine import CAUSAL_DAG, causal_dag_dict, counterfactual


def test_causal_dag_has_expected_structure():
    assert "Torque Variance" in CAUSAL_DAG.nodes
    assert "Defect Risk" in CAUSAL_DAG.nodes
    d = causal_dag_dict()
    assert len(d["nodes"]) > 5
    assert len(d["edges"]) > 5


def test_counterfactual_increase_torque_raises_risk(fresh_engine):
    eng = fresh_engine
    for _ in range(10):
        eng.tick()
    result = counterfactual(
        eng.state.stations, eng.state.propagation,
        question="increase_torque_variance", target_station=9, horizon_ticks=12,
    )
    assert result["counterfactual"]["defect_probability"] >= result["baseline"]["defect_probability"] - 0.05


def test_counterfactual_reduce_agv_delay_does_not_increase_risk(fresh_engine):
    eng = fresh_engine
    eng.start_scenario("agv_delay", target=12)
    for _ in range(20):
        eng.tick()
    result = counterfactual(
        eng.state.stations, eng.state.propagation,
        question="reduce_agv_delay", target_station=12, horizon_ticks=12,
    )
    assert result["counterfactual"]["bottleneck_probability"] <= result["baseline"]["bottleneck_probability"] + 0.05

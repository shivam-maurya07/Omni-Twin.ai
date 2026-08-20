from app.explainability.shap_explain import explain
from app.ml.predict import get_defect_bundle, predict_station


def test_defect_model_loads():
    bundle = get_defect_bundle()
    assert bundle["model"] is not None


def test_defect_probability_rises_with_torque_and_thermal_deviation():
    calm = {
        "cycle_time_ratio": 1.0, "queue_length": 0, "queue_growth_rate": 0, "health": 1.0,
        "temperature_dev": 0.05, "torque_variance": 0.05, "vibration": 0.1, "agv_delay": 0.0,
        "operator_dwell": 0.0, "incoming_risk": 0.0, "local_anomaly": 0.02,
        "downstream_capacity_ratio": 0.9,
    }
    stressed = dict(calm, torque_variance=0.7, temperature_dev=0.6, vibration=0.6,
                     incoming_risk=0.5, local_anomaly=0.6)

    p_calm = predict_station(calm)["defect_probability"]
    p_stressed = predict_station(stressed)["defect_probability"]
    assert p_stressed > p_calm


def test_shap_explanation_returns_ranked_factors():
    bundle = get_defect_bundle()
    feat = {
        "cycle_time_ratio": 1.3, "queue_length": 4, "queue_growth_rate": 2, "health": 0.6,
        "temperature_dev": 0.5, "torque_variance": 0.65, "vibration": 0.4, "agv_delay": 4.0,
        "operator_dwell": 1.0, "incoming_risk": 0.4, "local_anomaly": 0.5,
        "downstream_capacity_ratio": 0.3,
    }
    result = explain(bundle, feat)
    assert result["method"] in ("shap", "feature_importance_fallback")
    assert len(result["top_factors"]) == 5
    pct_sum = sum(f["contribution_pct"] for f in result["all_factors"])
    assert 80 <= pct_sum <= 120  # roughly sums to ~100% by construction

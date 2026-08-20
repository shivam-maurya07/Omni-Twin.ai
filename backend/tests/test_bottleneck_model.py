from app.ml.predict import get_bottleneck_bundle, predict_station


def test_bottleneck_model_loads():
    bundle = get_bottleneck_bundle()
    assert bundle["model"] is not None
    assert len(bundle["features"]) == 12


def test_bottleneck_probability_rises_with_queue_and_slow_cycle():
    calm = {
        "cycle_time_ratio": 1.0, "queue_length": 0, "queue_growth_rate": 0, "health": 1.0,
        "temperature_dev": 0.05, "torque_variance": 0.05, "vibration": 0.1, "agv_delay": 0.0,
        "operator_dwell": 0.0, "incoming_risk": 0.0, "local_anomaly": 0.02,
        "downstream_capacity_ratio": 0.9,
    }
    stressed = dict(calm, cycle_time_ratio=1.6, queue_length=6, queue_growth_rate=3,
                     health=0.5, incoming_risk=0.6, local_anomaly=0.5, downstream_capacity_ratio=0.1)

    p_calm = predict_station(calm)["bottleneck_probability"]
    p_stressed = predict_station(stressed)["bottleneck_probability"]
    assert p_stressed > p_calm

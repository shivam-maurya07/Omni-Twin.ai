from app.config import SENSORLESS_STATION_IDS


def test_sensorless_stations_configured(fresh_engine):
    eng = fresh_engine
    for sid in SENSORLESS_STATION_IDS:
        st = eng.state.stations[sid]
        assert st.has_physical_sensor is False


def test_virtual_sensor_produces_estimate_and_confidence(fresh_engine):
    eng = fresh_engine
    for _ in range(15):
        eng.tick()
    for sid in SENSORLESS_STATION_IDS:
        st = eng.state.stations[sid]
        assert st.estimated_temperature is not None
        assert st.estimated_confidence is not None
        assert 50.0 <= st.estimated_confidence <= 100.0


def test_public_dict_hides_ground_truth_for_sensorless_station(fresh_engine):
    eng = fresh_engine
    for _ in range(15):
        eng.tick()
    sid = SENSORLESS_STATION_IDS[0]
    st = eng.state.stations[sid]
    public = st.to_public_dict()
    # the exposed temperature must be the estimate, never the raw ground truth
    assert public["temperature"] == round(st.estimated_temperature, 2)
    assert public["has_physical_sensor"] is False


def test_sensored_station_exposes_ground_truth(fresh_engine):
    eng = fresh_engine
    for _ in range(15):
        eng.tick()
    st = eng.state.stations[1]
    public = st.to_public_dict()
    assert public["temperature"] == round(st.temperature, 2)
    assert public["has_physical_sensor"] is True

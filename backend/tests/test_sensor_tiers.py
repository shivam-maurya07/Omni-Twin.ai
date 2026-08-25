from app.config import MANUAL_CHECKLIST_STATION_IDS, VIRTUAL_SENSOR_STATION_IDS
from app.simulation.manual_checklist import (
    is_check_due, perform_automatic_check, record_manual_check, update_confidence_decay,
)


def test_sensor_tiers_assigned_correctly(fresh_engine):
    eng = fresh_engine
    for i in range(1, 31):
        st = eng.state.stations[i]
        if i in MANUAL_CHECKLIST_STATION_IDS:
            assert st.sensor_tier == "manual"
        elif i in VIRTUAL_SENSOR_STATION_IDS:
            assert st.sensor_tier == "virtual"
        else:
            assert st.sensor_tier == "full"


def test_manual_tier_stations_hide_live_telemetry(fresh_engine):
    eng = fresh_engine
    for _ in range(15):
        eng.tick()
    for i in MANUAL_CHECKLIST_STATION_IDS:
        public = eng.state.stations[i].to_public_dict()
        assert public["temperature"] is None
        assert public["torque"] is None
        assert public["vibration"] is None
        assert public["sensor_tier"] == "manual"


def test_full_tier_station_exposes_live_telemetry(fresh_engine):
    eng = fresh_engine
    for _ in range(15):
        eng.tick()
    st = eng.state.stations[1]
    assert st.sensor_tier == "full"
    public = st.to_public_dict()
    assert public["temperature"] is not None
    assert public["torque"] is not None


def test_manual_check_performed_on_schedule(fresh_engine):
    eng = fresh_engine
    manual_id = MANUAL_CHECKLIST_STATION_IDS[0]
    for _ in range(30):
        eng.tick()
    st = eng.state.stations[manual_id]
    # by tick 30 the check interval (25) should have fired at least once
    assert st.last_manual_check_tick is not None
    assert st.manual_check_result in ("pass", "flag")
    assert st.manual_check_confidence is not None


def test_manual_check_confidence_decays_between_checks():
    from app.twin_state import TwinState
    state = TwinState()
    manual_id = MANUAL_CHECKLIST_STATION_IDS[0]
    st = state.stations[manual_id]

    record_manual_check(st, tick=0, result="pass")
    fresh_confidence = st.manual_check_confidence

    update_confidence_decay(st, tick=50)  # long after the check interval
    stale_confidence = st.manual_check_confidence

    assert stale_confidence < fresh_confidence


def test_is_check_due_logic():
    from app.twin_state import TwinState
    state = TwinState()
    manual_id = MANUAL_CHECKLIST_STATION_IDS[0]
    st = state.stations[manual_id]

    assert is_check_due(st, tick=0) is True  # never checked yet
    record_manual_check(st, tick=10, result="pass")
    assert is_check_due(st, tick=15) is False  # within the interval
    assert is_check_due(st, tick=40) is True  # well past the interval


def test_automatic_check_flags_high_predicted_risk():
    from app.twin_state import TwinState
    state = TwinState()
    manual_id = MANUAL_CHECKLIST_STATION_IDS[0]
    st = state.stations[manual_id]

    perform_automatic_check(st, tick=1, model_defect_probability=0.9)
    assert st.manual_check_result == "flag"

    perform_automatic_check(st, tick=2, model_defect_probability=0.05)
    assert st.manual_check_result == "pass"


def test_manual_check_submission_endpoint_updates_state():
    """Operators can submit a checklist result directly at any time --
    the literal 'operator input' workaround for a data gap."""
    from app.twin_state import TwinState
    state = TwinState()
    manual_id = MANUAL_CHECKLIST_STATION_IDS[0]
    st = state.stations[manual_id]

    record_manual_check(st, tick=5, result="flag")
    assert st.manual_check_result == "flag"
    assert st.last_manual_check_tick == 5


def test_virtual_and_manual_tiers_are_disjoint():
    assert set(MANUAL_CHECKLIST_STATION_IDS).isdisjoint(set(VIRTUAL_SENSOR_STATION_IDS))

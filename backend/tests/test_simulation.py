from app.config import NUM_STATIONS


def test_simulation_ticks_advance(fresh_engine):
    eng = fresh_engine
    assert eng.state.tick == 0
    for _ in range(10):
        eng.tick()
    assert eng.state.tick == 10


def test_vehicles_spawn_and_move(fresh_engine):
    eng = fresh_engine
    for _ in range(40):
        eng.tick()
    assert len(eng.state.vehicles) > 0
    # at least one vehicle should have progressed past the first station
    assert any(v.current_station and v.current_station > 1 for v in eng.state.vehicles.values())


def test_normal_operation_keeps_health_high(fresh_engine):
    eng = fresh_engine
    for _ in range(60):
        eng.tick()
    avg_health = sum(s.health for s in eng.state.stations.values()) / NUM_STATIONS
    assert avg_health > 0.9


def test_reset_restores_clean_state(fresh_engine):
    eng = fresh_engine
    for _ in range(30):
        eng.tick()
    assert eng.state.tick == 30
    eng.reset()
    assert eng.state.tick == 0
    assert len(eng.state.vehicles) == 0
    assert eng.state.active_scenario == "normal"


def test_scenario_injection_degrades_target_station(fresh_engine):
    eng = fresh_engine
    eng.start_scenario("torque_drift", target=9)
    for _ in range(40):
        eng.tick()
    st9 = eng.state.stations[9]
    assert st9.local_anomaly > 0.2
    assert st9.health < 1.0


def test_propagation_reaches_downstream_station(fresh_engine):
    """This is the core story: an anomaly at station 9 should raise
    incoming_risk at a downstream station within a reasonable number of
    ticks, without that station's own local anomaly being injected."""
    eng = fresh_engine
    eng.start_scenario("torque_drift", target=9)
    for _ in range(70):
        eng.tick()
    st12 = eng.state.stations[12]
    assert st12.local_anomaly < 0.15  # no anomaly was injected there directly
    assert st12.incoming_risk > 0.0 or any(
        eng.state.stations[i].incoming_risk > 0.0 for i in (10, 11, 12, 13)
    )


def test_intermittent_fault_actually_flickers(fresh_engine):
    """The intermittent scenario must genuinely go dormant between bursts
    (a smooth ramp would defeat the point of modelling a hard-to-isolate,
    non-continuous issue)."""
    eng = fresh_engine
    eng.start_scenario("intermittent_fault", target=22)
    local_anomaly_samples = []
    for _ in range(40):
        eng.tick()
        local_anomaly_samples.append(eng.state.stations[22].local_anomaly)
    # it should be elevated at some point and much lower at another --
    # i.e. not monotonically increasing like the other scenarios
    assert max(local_anomaly_samples) > 0.2
    assert min(local_anomaly_samples[5:]) < max(local_anomaly_samples) * 0.6

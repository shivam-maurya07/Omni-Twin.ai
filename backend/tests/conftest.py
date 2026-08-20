import pytest

from app.ml.predict import ensure_models
from app.simulation.engine import SimulationEngine
from app.twin_state import TwinState


@pytest.fixture(scope="session", autouse=True)
def _bootstrap_models():
    """Train (or load cached) models once for the whole test session."""
    ensure_models(num_trajectories=40, ticks_per_trajectory=130)


@pytest.fixture
def fresh_engine():
    state = TwinState()
    engine = SimulationEngine(state, seed=7)
    return engine

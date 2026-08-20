from __future__ import annotations

import logging
import os

import joblib
import pandas as pd

from app.config import GENERATED_DATA_DIR, RANDOM_SEED
from app.ml.features import FEATURE_NAMES
from app.ml.train import BOTTLENECK_MODEL_PATH, DEFECT_MODEL_PATH, models_exist, train_and_save

log = logging.getLogger("omnitwin.ml")

_bottleneck_bundle = None
_defect_bundle = None


def ensure_models(num_trajectories: int = 40, ticks_per_trajectory: int = 130) -> dict:
    """Called once at API startup. If trained models are already on disk,
    load them. Otherwise generate the synthetic dataset and train them --
    so `docker compose up` / `uvicorn app.main:app` works with zero manual
    setup steps, per the hackathon "auto-initialize" requirement."""
    global _bottleneck_bundle, _defect_bundle

    if not models_exist():
        log.info("No trained models found -- generating synthetic dataset and training now...")
        from app.ml.synthetic_world import SyntheticWorldGenerator

        gen = SyntheticWorldGenerator(seed=RANDOM_SEED)
        df = gen.generate_dataset(num_trajectories, ticks_per_trajectory)
        os.makedirs(GENERATED_DATA_DIR, exist_ok=True)
        dataset_path = os.path.join(GENERATED_DATA_DIR, "training_dataset.csv")
        df.to_csv(dataset_path, index=False)
        metrics = train_and_save(df)
        log.info("Model training complete: %s", metrics)
    else:
        log.info("Loading previously trained models from models_store/")

    _bottleneck_bundle = joblib.load(BOTTLENECK_MODEL_PATH)
    _defect_bundle = joblib.load(DEFECT_MODEL_PATH)
    return {"loaded": True}


def get_bottleneck_bundle():
    if _bottleneck_bundle is None:
        ensure_models()
    return _bottleneck_bundle


def get_defect_bundle():
    if _defect_bundle is None:
        ensure_models()
    return _defect_bundle


def predict_station(feat: dict) -> dict:
    return predict_batch([feat])[0]


def predict_batch(feats: list) -> list:
    """Batched prediction across many stations/rows in a single call --
    critical for performance: calling predict_proba once per row has
    heavy per-call overhead in scikit-learn, and the live tick loop needs
    to score 30 stations every tick."""
    if not feats:
        return []
    rows = pd.DataFrame([[f[name] for name in FEATURE_NAMES] for f in feats], columns=FEATURE_NAMES)

    bn_bundle = get_bottleneck_bundle()
    dfc_bundle = get_defect_bundle()

    bottleneck_proba = bn_bundle["model"].predict_proba(rows)[:, 1]
    defect_proba = dfc_bundle["model"].predict_proba(rows)[:, 1]

    return [
        {"bottleneck_probability": float(bottleneck_proba[i]), "defect_probability": float(defect_proba[i])}
        for i in range(len(feats))
    ]


DEFECT_CLASS_MAP = {
    "torque_variance": "Chassis Misalignment",
    "temperature_dev": "Paint / Thermal Defect",
    "vibration": "Weld Quality Deviation",
    "agv_delay": "Component Alignment Error",
    "operator_dwell": "Door Fitment Deviation",
    "incoming_risk": "Cascading Torque Failure",
}


DEFECT_CLASS_NORMALIZERS = {
    "torque_variance": 1.0,      # already ~0..1 (abs(torque-100)/40)
    "temperature_dev": 1.0,      # already ~0..1 (abs(temp-ambient)/30)
    "vibration": 1.2,            # raw vibration units -> divide to ~0..1
    "agv_delay": 25.0,           # raw seconds -> divide to ~0..1
    "operator_dwell": 15.0,      # raw seconds -> divide to ~0..1
    "incoming_risk": 1.0,        # already 0..1
}


def dominant_defect_class(feat: dict) -> str:
    """Rule-based (not ML) mapping from whichever feature currently
    dominates to a plausible defect class label, purely for a readable UI.
    The probability itself always comes from the trained model above.
    Every candidate is normalized onto a comparable ~0..1 scale first --
    comparing raw feature magnitudes directly would let a large-but-mild
    signal like agv_delay (measured in seconds) outrank a genuinely
    dominant but pre-normalized signal like torque_variance."""
    candidates = {
        k: feat.get(k, 0.0) / DEFECT_CLASS_NORMALIZERS[k] for k in DEFECT_CLASS_MAP
    }
    top = max(candidates, key=candidates.get)
    return DEFECT_CLASS_MAP[top]

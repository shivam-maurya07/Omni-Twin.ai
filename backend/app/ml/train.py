from __future__ import annotations

import os

import joblib
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score, accuracy_score

from app.config import MODELS_DIR, RANDOM_SEED
from app.ml.features import FEATURE_NAMES

BOTTLENECK_MODEL_PATH = os.path.join(MODELS_DIR, "bottleneck_model.pkl")
DEFECT_MODEL_PATH = os.path.join(MODELS_DIR, "defect_model.pkl")
METRICS_PATH = os.path.join(MODELS_DIR, "metrics.json")


def _train_one(df: pd.DataFrame, label_col: str):
    X = df[FEATURE_NAMES]
    y = df[label_col]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_SEED, stratify=y if y.nunique() > 1 else None
    )
    model = RandomForestClassifier(
        n_estimators=90, max_depth=8, min_samples_leaf=6,
        random_state=RANDOM_SEED, n_jobs=-1, class_weight="balanced_subsample",
    )
    model.fit(X_train, y_train)
    proba = model.predict_proba(X_test)[:, 1]
    preds = model.predict(X_test)
    metrics = {
        "accuracy": float(accuracy_score(y_test, preds)),
        "roc_auc": float(roc_auc_score(y_test, proba)) if y_test.nunique() > 1 else None,
        "positive_rate_train": float(y_train.mean()),
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
    }
    return model, metrics


def train_and_save(df: pd.DataFrame) -> dict:
    os.makedirs(MODELS_DIR, exist_ok=True)

    bottleneck_model, bottleneck_metrics = _train_one(df, "bottleneck_label")
    joblib.dump({"model": bottleneck_model, "features": FEATURE_NAMES}, BOTTLENECK_MODEL_PATH)

    defect_model, defect_metrics = _train_one(df, "defect_label")
    joblib.dump({"model": defect_model, "features": FEATURE_NAMES}, DEFECT_MODEL_PATH)

    all_metrics = {"bottleneck_model": bottleneck_metrics, "defect_model": defect_metrics}
    import json
    with open(METRICS_PATH, "w") as f:
        json.dump(all_metrics, f, indent=2)
    return all_metrics


def models_exist() -> bool:
    return os.path.exists(BOTTLENECK_MODEL_PATH) and os.path.exists(DEFECT_MODEL_PATH)

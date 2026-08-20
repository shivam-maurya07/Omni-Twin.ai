from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from app.ml.features import FEATURE_NAMES

log = logging.getLogger("omnitwin.explain")

FRIENDLY_NAMES = {
    "cycle_time_ratio": "Cycle-time deviation",
    "queue_length": "Queue length",
    "queue_growth_rate": "Queue growth rate",
    "health": "Machine health",
    "temperature_dev": "Thermal drift",
    "torque_variance": "Torque variance",
    "vibration": "Vibration",
    "agv_delay": "AGV / material delay",
    "operator_dwell": "Operator dwell",
    "incoming_risk": "Upstream propagated risk",
    "local_anomaly": "Local anomaly signal",
    "downstream_capacity_ratio": "Downstream buffer headroom",
}


def explain(model_bundle: dict, feat: dict, top_k: int = 5) -> dict:
    row = pd.DataFrame([[feat[name] for name in FEATURE_NAMES]], columns=FEATURE_NAMES)
    model = model_bundle["model"]

    try:
        import shap

        explainer = shap.TreeExplainer(model)
        raw = explainer.shap_values(row)
        # SHAP's TreeExplainer output shape has changed across versions:
        #   - older: list[class][n_samples, n_features]
        #   - newer: ndarray[n_samples, n_features, n_classes]
        # Handle both explicitly rather than blindly flattening, which
        # would silently interleave classes and corrupt the attribution.
        if isinstance(raw, list):
            values = np.asarray(raw[1])[0]
        else:
            arr = np.asarray(raw)
            if arr.ndim == 3:
                values = arr[0, :, 1]
            elif arr.ndim == 2:
                values = arr[0]
            else:
                values = arr.reshape(-1)
        values = np.asarray(values, dtype=float).reshape(-1)
        if values.shape[0] != len(FEATURE_NAMES):
            raise ValueError(f"unexpected SHAP output shape {values.shape}")
        method = "shap"
    except Exception as exc:  # pragma: no cover - defensive fallback
        log.warning("SHAP explanation failed (%s); using feature-importance fallback", exc)
        importances = np.asarray(model.feature_importances_)
        centered = row.iloc[0].values - 0.5
        values = importances * np.sign(centered) * np.abs(centered)
        method = "feature_importance_fallback"

    total = float(np.sum(np.abs(values))) or 1.0
    contributions = [
        {
            "feature": name,
            "label": FRIENDLY_NAMES.get(name, name),
            "value": float(feat[name]),
            "shap_value": float(values[i]),
            "contribution_pct": round(100.0 * abs(values[i]) / total, 1),
            "direction": "increases_risk" if values[i] > 0 else "decreases_risk",
        }
        for i, name in enumerate(FEATURE_NAMES)
    ]
    contributions.sort(key=lambda c: abs(c["shap_value"]), reverse=True)
    return {"method": method, "top_factors": contributions[:top_k], "all_factors": contributions}

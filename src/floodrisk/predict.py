"""Inference API: one place that turns numbers into a warning.

The dashboard never loads a pickle itself and never re-implements the feature
formulas. It calls :class:`FloodRiskPredictor`, which owns the saved pipeline
(engineering + imputation + scaling + encoding + classifier) and the tuned
decision threshold.

Two different outputs, deliberately kept apart
----------------------------------------------
1. ``prediction`` -- the model's binary output (0/1) at the stored threshold.
   This is the only thing the classifier actually produces.
2. ``risk_level`` -- a UI convenience band (Low / Moderate / High) derived from
   the probability. It is a presentation choice made by this module, not a class
   the model was trained to predict, and it is documented as such in the report.
"""
from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from .config import MODEL_BUNDLE_PATH
from .preprocessing import clip_to_domain, coerce_input_frame

# (lower inclusive, upper exclusive, label)
RISK_BANDS = [(0.00, 0.35, "Low"),
              (0.35, 0.65, "Moderate"),
              (0.65, 1.01, "High")]

RISK_MESSAGES = {
    "Low": "No flood expected in this window. Routine monitoring is enough.",
    "Moderate": "Conditions are borderline. Issue an advisory and watch the next "
                "rainfall update closely.",
    "High": "Elevated flash-flood risk. Alert the district control room and verify "
            "evacuation routes for low-lying hamlets.",
}


def risk_level(probability: float) -> str:
    """Band a probability into a human-readable risk level."""
    for low, high, label in RISK_BANDS:
        if low <= probability < high:
            return label
    return "High"


class FloodRiskPredictor:
    """Thin wrapper around the persisted sklearn pipeline."""

    def __init__(self, bundle: dict):
        self.bundle = bundle
        self.pipeline = bundle["pipeline"]
        self.model_name = bundle.get("model_name", "unknown")
        self.threshold = float(bundle.get("threshold", 0.5))
        self.metadata = {k: v for k, v in bundle.items()
                         if k not in {"pipeline", "feature_columns"}}

    # ------------------------------------------------------------------ #
    @classmethod
    def load(cls, path: str | Path = MODEL_BUNDLE_PATH) -> "FloodRiskPredictor":
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(
                f"No trained model at {path}. Run `python scripts/run_training.py` first.")
        return cls(joblib.load(path))

    # ------------------------------------------------------------------ #
    def predict_frame(self, df: pd.DataFrame, threshold: float | None = None) -> pd.DataFrame:
        """Score a batch of records (one row per location-time)."""
        thr = self.threshold if threshold is None else float(threshold)
        frame = clip_to_domain(coerce_input_frame(df))
        prob = self.pipeline.predict_proba(frame)[:, 1]
        out = frame.copy()
        out["flood_probability"] = np.round(prob, 4)
        out["prediction"] = (prob >= thr).astype(int)
        out["risk_level"] = [risk_level(p) for p in prob]
        out["threshold_used"] = thr
        return out

    def predict_one(self, record: dict, threshold: float | None = None) -> dict:
        """Score a single record and return a dashboard-friendly dict."""
        row = self.predict_frame(pd.DataFrame([record]), threshold).iloc[0]
        prob = float(row["flood_probability"])
        level = str(row["risk_level"])
        return {
            "flood_probability": prob,
            "prediction": int(row["prediction"]),
            "prediction_label": "FLOOD EXPECTED" if int(row["prediction"]) else "NO FLOOD",
            "risk_level": level,
            "risk_message": RISK_MESSAGES[level],
            "threshold_used": float(row["threshold_used"]),
            "model": self.model_name,
        }

    def explain_one(self, record: dict, reference: pd.DataFrame | None = None) -> pd.DataFrame:
        """Model-agnostic local explanation via one-feature-at-a-time sensitivity.

        For each input we replace it with a typical (median/mode) reference value
        and measure how the predicted probability moves. Positive delta = the
        feature is *pushing risk up* for this specific record.
        """
        from .features import add_engineered_features

        frame = clip_to_domain(coerce_input_frame(pd.DataFrame([record])))
        base = float(self.pipeline.predict_proba(frame)[:, 1][0])

        if reference is None:
            reference = _default_reference(frame)
        ref_frame = frame.copy()
        rows = []
        for col in frame.columns:
            if col not in reference.columns:
                continue
            if frame[col].dtype.kind in "if" or pd.api.types.is_integer_dtype(frame[col]):
                ref_frame[col] = reference[col].iloc[0]
            else:
                ref_frame[col] = reference[col].iloc[0]
            prob = float(self.pipeline.predict_proba(ref_frame)[:, 1][0])
            rows.append({"feature": col, "value": frame[col].iloc[0],
                         "reference": reference[col].iloc[0],
                         "delta_probability": round(base - prob, 4)})
            ref_frame[col] = frame[col].iloc[0]
        return (pd.DataFrame(rows)
                .assign(abs_delta=lambda d: d["delta_probability"].abs())
                .sort_values("abs_delta", ascending=False)
                .drop(columns="abs_delta").reset_index(drop=True))


def _default_reference(frame: pd.DataFrame) -> pd.DataFrame:
    """A 'typical monsoon day' used as the explanation baseline."""
    ref = frame.copy()
    ref["rainfall_intensity_mm_hr"] = 2.0
    ref["cumulative_rainfall_mm"] = 20.0
    ref["prev_rainfall_history_mm"] = 30.0
    ref["soil_moisture_pct"] = 25.0
    ref["slope_deg"] = 20.0
    ref["river_proximity_m"] = 1200.0
    ref["drainage_density_km_per_km2"] = 2.5
    ref["temperature_c"] = 20.0
    ref["humidity_pct"] = 70.0
    ref["prediction_window_hr"] = 6
    ref["land_cover"] = "Forest"
    return ref

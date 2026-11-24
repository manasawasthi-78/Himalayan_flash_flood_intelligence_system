"""Feature engineering: turning raw measurements into hydrological indicators.

Why engineer at all?
--------------------
A tree can learn interactions on its own, but a linear model (logistic
regression, SVM) cannot invent ``rainfall x slope``. Giving every model the same
physically meaningful combinations makes the comparison fair and makes the
model easier to explain to a district officer.

Two hard rules followed here:

1. **No target leakage.** Nothing in this file touches ``y``.
2. **No train/test leakage.** Every transform is deterministic and stateless, and
   it lives inside the sklearn Pipeline, so it is re-applied identically at
   inference time. (The dashboard never re-implements the formulas.)
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .config import (
    CATEGORICAL_FEATURES,
    ENGINEERED_FEATURES,
    MODEL_FEATURES,
    NUMERIC_FEATURES,
)

# Same table as the simulator, used here as domain knowledge.
RUNOFF_COEFF = {"Forest": 0.32, "Shrubland": 0.45, "Grassland": 0.50,
                "Agriculture": 0.62, "Barren": 0.70, "Urban": 0.85}


def add_engineered_features(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of ``df`` with the engineered columns appended.

    Formula summary (all NaN-safe: NaN in -> NaN out, imputed later):

    runoff_index          cumulative_rainfall * runoff_coefficient(land_cover)
    saturation_pressure   soil_moisture * cumulative_rainfall / 100
    concentration_time_hr (river_distance_km) / (0.35 + 0.08 * slope)
    flashiness_index      rainfall_intensity * slope / 10
    antecedent_wetness    prev_7day_rain / (soil_moisture + 1)
    month_sin/cos         sin, cos of the month (cyclical seasonality)
    """
    out = df.copy()

    cover_coef = (out["land_cover"].map(RUNOFF_COEFF)
                  if "land_cover" in out.columns else pd.Series(0.5, index=out.index))
    cover_coef = cover_coef.fillna(0.55)

    out["runoff_index"] = out["cumulative_rainfall_mm"] * cover_coef
    out["saturation_pressure"] = out["soil_moisture_pct"] * out["cumulative_rainfall_mm"] / 100.0
    out["concentration_time_hr"] = (
        (out["river_proximity_m"] / 1000.0)
        / np.maximum(0.35 + 0.08 * out["slope_deg"], 0.10)
    )
    out["flashiness_index"] = out["rainfall_intensity_mm_hr"] * out["slope_deg"] / 10.0
    out["antecedent_wetness"] = (
        out["prev_rainfall_history_mm"] / (out["soil_moisture_pct"] + 1.0)
    )

    month = pd.to_numeric(out.get("month", pd.Series(7, index=out.index)),
                          errors="coerce").fillna(7)
    out["month_sin"] = np.sin(2 * np.pi * month / 12.0)
    out["month_cos"] = np.cos(2 * np.pi * month / 12.0)

    return out


class FloodFeatureEngineer(BaseEstimator, TransformerMixin):
    """Stateless sklearn transformer that produces the final model matrix."""

    def __init__(self, add_engineered: bool = True):
        self.add_engineered = add_engineered

    def fit(self, X, y=None):                      # noqa: D401 - sklearn API
        self.feature_names_in_ = list(pd.DataFrame(X).columns)
        self.numeric_columns_ = list(NUMERIC_FEATURES + ENGINEERED_FEATURES)
        self.categorical_columns_ = list(CATEGORICAL_FEATURES)
        self.feature_names_out_ = self.numeric_columns_ + self.categorical_columns_
        return self

    def transform(self, X):
        df = pd.DataFrame(X) if not isinstance(X, pd.DataFrame) else X.copy()
        if self.add_engineered:
            df = add_engineered_features(df)
        for col in self.numeric_columns_:
            if col not in df.columns:
                df[col] = np.nan
        for col in self.categorical_columns_:
            if col not in df.columns:
                df[col] = "Forest"
        return df[self.feature_names_out_]

    def get_feature_names_out(self, input_features=None):
        return np.asarray(self.feature_names_out_, dtype=object)


def build_preprocessor(scale: bool = True, one_hot: bool = True) -> ColumnTransformer:
    """Impute + (optionally) scale numerics, encode categoricals.

    Parameters
    ----------
    scale : standardise numerics. Needed by Logistic Regression, SVM and KNN
            (distance/gradient based). Trees do not need it.
    one_hot : one-hot encode land cover. For tree ensembles we instead use
              ordinal integers when ``one_hot=False`` (kept for the experiment
              comparing encoding strategies).

    Both steps are fitted on training data only -- this is the leakage-free path.
    """
    if not one_hot:
        raise ValueError("This project ships with one-hot encoding only; "
                         "see the notebook section on encoding for the comparison.")
    num_steps = [("imputer", SimpleImputer(strategy="median"))]
    if scale:
        num_steps.append(("scaler", StandardScaler()))

    return ColumnTransformer(
        transformers=[
            ("num", Pipeline(num_steps), MODEL_FEATURES),
            ("cat", Pipeline([
                ("imputer", SimpleImputer(strategy="most_frequent")),
                ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
            ]), CATEGORICAL_FEATURES),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )


def make_feature_pipeline(scale: bool = True) -> Pipeline:
    """Engineering -> imputation/scaling/encoding, as one reusable block."""
    return Pipeline([
        ("features", FloodFeatureEngineer()),
        ("preprocess", build_preprocessor(scale=scale)),
    ])

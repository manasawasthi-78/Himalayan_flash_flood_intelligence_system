"""Data cleaning, encoding and missing-value handling.

Design decision worth defending in a viva
-----------------------------------------
Missing values are **not** filled here. This module only *repairs* the table:

* fixes column names and category spellings,
* converts numeric columns that were read as text,
* turns physically impossible values (soil moisture 130 %, negative distance)
  into ``NaN`` instead of silently keeping them,
* drops exact duplicate rows,
* derives ``month`` / ``year`` from the date.

The actual imputation and scaling happen **inside the scikit-learn Pipeline**
(see :func:`floodrisk.features.build_preprocessor`). Why? Because a median
computed over the whole dataset leaks information from the test set into
training. Fitting the imputer on the training fold only is the correct, leakage-
free way to handle missing data.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import (
    CATEGORICAL_FEATURES,
    CLEAN_DATASET_PATH,
    MAX_MISSING_SHARE,
    NUMERIC_FEATURES,
    PHYSICAL_BOUNDS,
    RAW_DATASET_PATH,
    TARGET,
)

# Every spelling seen in the wild -> one canonical label.
LAND_COVER_ALIASES = {
    "forest": "Forest", "forestry": "Forest", "forested": "Forest",
    "shrubland": "Shrubland", "shrub": "Shrubland", "shrub land": "Shrubland",
    "grassland": "Grassland", "grass land": "Grassland", "grass": "Grassland",
    "agriculture": "Agriculture", "agri": "Agriculture", "cropland": "Agriculture",
    "farmland": "Agriculture", "agricultural": "Agriculture",
    "barren": "Barren", "barren land": "Barren", "bare": "Barren",
    "urban": "Urban", "built-up": "Urban", "builtup": "Urban", "settlement": "Urban",
}

CANONICAL_LAND_COVER = ["Agriculture", "Barren", "Forest", "Grassland", "Shrubland", "Urban"]


def standardise_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Normalise headers: strip, lower-case, spaces/dashes -> underscores."""
    df = df.copy()
    df.columns = (df.columns.astype(str).str.strip().str.lower()
                  .str.replace(r"[\s\-/]+", "_", regex=True)
                  .str.replace(r"[^0-9a-z_]", "", regex=True))
    return df


def clean_land_cover(series: pd.Series) -> pd.Series:
    """Map messy spellings onto the six canonical land-cover classes."""
    cleaned = (series.astype("string").str.strip().str.lower()
               .map(LAND_COVER_ALIASES))
    return cleaned.astype("object")


def enforce_physical_bounds(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Out-of-range values become NaN (they are not measurements any more)."""
    df = df.copy()
    report: dict[str, int] = {}
    for col, (low, high) in PHYSICAL_BOUNDS.items():
        if col not in df.columns:
            continue
        numeric = pd.to_numeric(df[col], errors="coerce")
        bad = numeric.notna() & ((numeric < low) | (numeric > high))
        if bad.any():
            report[col] = int(bad.sum())
            numeric = numeric.mask(bad)
        df[col] = numeric
    return df, report


def add_time_features(df: pd.DataFrame) -> pd.DataFrame:
    """Derive month/year; the cyclical encoding happens in feature engineering."""
    df = df.copy()
    dates = pd.to_datetime(df["observation_date"], errors="coerce")
    df["month"] = dates.dt.month.astype("Int64")
    df["year"] = dates.dt.year.astype("Int64")
    return df


def missingness_report(df: pd.DataFrame) -> pd.DataFrame:
    """Per-column missing counts and shares, sorted by severity."""
    out = pd.DataFrame({
        "column": df.columns,
        "missing": [int(df[c].isna().sum()) for c in df.columns],
    })
    out["missing_pct"] = (out["missing"] / max(len(df), 1) * 100).round(2)
    return out.sort_values("missing_pct", ascending=False).reset_index(drop=True)


def load_and_clean(path=None, verbose: bool = True) -> pd.DataFrame:
    """Read the raw CSV and return a cleaned, typed DataFrame.

    The returned frame may still contain NaN -- that is intentional and is
    handled inside the model pipeline.
    """
    path = path or RAW_DATASET_PATH
    df = standardise_columns(pd.read_csv(path))
    raw_rows = len(df)

    # 1) exact duplicates
    df = df.drop_duplicates().reset_index(drop=True)
    duplicates_removed = raw_rows - len(df)

    # 2) numeric coercion (some sensors write text like "12.4" or "-")
    for col in NUMERIC_FEATURES:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # 3) categories
    if "land_cover" in df.columns:
        df["land_cover"] = clean_land_cover(df["land_cover"])

    # 4) physical plausibility
    df, bound_report = enforce_physical_bounds(df)

    # 5) time features
    df = add_time_features(df)
    df = df.dropna(subset=[TARGET, "month"]).reset_index(drop=True)
    df[TARGET] = df[TARGET].astype(int)

    # 6) columns that are too broken to use at all
    dropped_cols = []
    miss = df.isna().mean()
    for col in NUMERIC_FEATURES:
        if col in df.columns and miss.get(col, 0) > MAX_MISSING_SHARE:
            dropped_cols.append(col)
    if dropped_cols:
        df = df.drop(columns=dropped_cols)

    if verbose:
        print(f"[preprocessing] rows read           : {raw_rows}")
        print(f"[preprocessing] duplicates dropped  : {duplicates_removed}")
        print(f"[preprocessing] impossible values   : {bound_report or 'none'}")
        print(f"[preprocessing] columns dropped     : {dropped_cols or 'none'}")
        print(f"[preprocessing] rows kept           : {len(df)}")
        print(f"[preprocessing] target rate         : {df[TARGET].mean():.3f}")
        print(f"[preprocessing] land-cover classes  : "
              f"{sorted(df['land_cover'].dropna().unique().tolist())}")
    return df


def save_clean(df: pd.DataFrame, path=None) -> None:
    path = path or CLEAN_DATASET_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    print(f"[preprocessing] wrote {path}  ({len(df)} rows)")


def assert_schema(df: pd.DataFrame) -> None:
    """Fail fast if a required column is missing."""
    required = NUMERIC_FEATURES + CATEGORICAL_FEATURES + [TARGET]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"dataset is missing required columns: {missing}")


def coerce_input_frame(record: dict | pd.DataFrame) -> pd.DataFrame:
    """Turn a user-supplied dict (dashboard) into one clean feature row."""
    df = pd.DataFrame([record]) if isinstance(record, dict) else record.copy()
    df = standardise_columns(df)
    for col in NUMERIC_FEATURES:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "land_cover" in df.columns:
        df["land_cover"] = clean_land_cover(df["land_cover"]).fillna("Forest")
    if "observation_date" in df.columns:
        df = add_time_features(df)
    if "month" not in df.columns:
        df["month"] = 7          # only used for the cyclical encoding
    df["month"] = pd.to_numeric(df["month"], errors="coerce").fillna(7).astype(int)
    # Missing model inputs are imputed by the pipeline, but every modelled
    # column must at least exist so the ColumnTransformer can address it.
    for col in NUMERIC_FEATURES:
        if col not in df.columns:
            df[col] = np.nan
    return df


def clip_to_domain(df: pd.DataFrame) -> pd.DataFrame:
    """Clip dashboard inputs into physically meaningful ranges."""
    df = df.copy()
    for col, (low, high) in PHYSICAL_BOUNDS.items():
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").clip(low, high)
    return df

"""Single source of truth for paths, schema and feature metadata.

Keeping this in one module means the training script, the evaluation script
and the Streamlit dashboard can never silently disagree about which columns
are features and which one is the label.
"""
from __future__ import annotations

from pathlib import Path

# --------------------------------------------------------------------------- #
# Paths
# --------------------------------------------------------------------------- #
PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
DATA_RAW = DATA_DIR / "raw"
DATA_PROCESSED = DATA_DIR / "processed"
DATA_REFERENCE = DATA_DIR / "reference"
MODELS_DIR = PROJECT_ROOT / "models"
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

RAW_DATASET_PATH = DATA_RAW / "flood_risk_raw.csv"
CLEAN_DATASET_PATH = DATA_PROCESSED / "flood_risk_clean.csv"
LOCATIONS_PATH = DATA_REFERENCE / "hilly_stations.csv"

MODEL_BUNDLE_PATH = MODELS_DIR / "flood_risk_pipeline.joblib"
METRICS_PATH = MODELS_DIR / "metrics.json"
CV_RESULTS_PATH = MODELS_DIR / "cv_results.csv"
COMPARISON_PATH = MODELS_DIR / "model_comparison.csv"

# --------------------------------------------------------------------------- #
# Experiment settings
# --------------------------------------------------------------------------- #
RANDOM_STATE = 42
TEST_SIZE = 0.20
CV_FOLDS = 5
# Recall is the metric we care most about: a missed flood (false negative) is
# far more expensive than a false alarm (false positive).
F_BETA_FOR_THRESHOLD = 2.0      # beta = 2 weights recall 2x more than precision
TARGET_RECALL = 0.90            # operational target used for threshold reporting

# --------------------------------------------------------------------------- #
# Schema
# --------------------------------------------------------------------------- #
TARGET = "flood_within_window"

ID_COLUMNS = ["event_id", "observation_date", "location_name", "state", "data_source"]

# Raw predictor columns as they appear in the CSV (before engineering).
NUMERIC_FEATURES = [
    "rainfall_intensity_mm_hr",
    "cumulative_rainfall_mm",
    "soil_moisture_pct",
    "slope_deg",
    "elevation_m",
    "river_proximity_m",
    "drainage_density_km_per_km2",
    "temperature_c",
    "humidity_pct",
    "prev_rainfall_history_mm",
    "latitude",
    "longitude",
    "prediction_window_hr",
]

CATEGORICAL_FEATURES = ["land_cover"]

# month is derived during cleaning and used for cyclical encoding.
TIME_COLUMNS = ["month", "year"]

# Columns produced by FeatureEngineer (see features.py).
ENGINEERED_FEATURES = [
    "runoff_index",
    "saturation_pressure",
    "concentration_time_hr",
    "flashiness_index",
    "antecedent_wetness",
    "month_sin",
    "month_cos",
]

MODEL_FEATURES = NUMERIC_FEATURES + ENGINEERED_FEATURES

# --------------------------------------------------------------------------- #
# Physical plausibility bounds used for data cleaning.
# Values outside these ranges are treated as sensor / transcription errors.
# --------------------------------------------------------------------------- #
PHYSICAL_BOUNDS = {
    "rainfall_intensity_mm_hr": (0.0, 300.0),
    "cumulative_rainfall_mm": (0.0, 2000.0),
    "soil_moisture_pct": (0.0, 100.0),
    "slope_deg": (0.0, 75.0),
    "elevation_m": (-100.0, 9000.0),
    "river_proximity_m": (0.0, 50_000.0),
    "drainage_density_km_per_km2": (0.0, 20.0),
    "temperature_c": (-30.0, 55.0),
    "humidity_pct": (0.0, 100.0),
    "prev_rainfall_history_mm": (0.0, 2000.0),
    "latitude": (-90.0, 90.0),
    "longitude": (-180.0, 180.0),
    "prediction_window_hr": (1.0, 72.0),
}

# Socially-important metadata: many rows can be missing in a *specific*
# column, so we cap the share we are willing to impute per column.
MAX_MISSING_SHARE = 0.40

# --------------------------------------------------------------------------- #
# Data dictionary + why each feature physically matters
# --------------------------------------------------------------------------- #
FEATURE_RATIONALE = {
    "rainfall_intensity_mm_hr": (
        "mm/hr",
        "Rainfall rate is the primary trigger of flash floods. Intensity (not just "
        "daily total) decides whether the soil infiltration capacity is exceeded, so "
        "a short 60 mm/hr burst is often more dangerous than 60 mm spread over a day.",
    ),
    "cumulative_rainfall_mm": (
        "mm",
        "Total rainfall over the event window. Once the catchment is saturated, "
        "additional rain is converted almost entirely to surface runoff.",
    ),
    "soil_moisture_pct": (
        "% (volumetric)",
        "Antecedent soil wetness controls the infiltration-excess threshold. Wet soil "
        "(> 35 %) cannot absorb new rain, so the same storm produces a much larger flood peak.",
    ),
    "slope_deg": (
        "degrees",
        "Steep hill slopes shorten the time of concentration: water reaches the channel "
        "in minutes instead of hours, which is exactly what makes a flood 'flashy'.",
    ),
    "elevation_m": (
        "m a.s.l.",
        "Elevation drives orographic enhancement of rainfall and temperature; it also "
        "positions a site relative to the valley floor where water accumulates.",
    ),
    "river_proximity_m": (
        "m",
        "Distance to the nearest stream/river channel. Small values mean the site is in "
        "the floodplain, so it responds almost immediately to upstream runoff.",
    ),
    "drainage_density_km_per_km2": (
        "km/km2",
        "Length of channels per unit area. High drainage density means water is "
        "concentrated quickly into channels, raising peak discharge.",
    ),
    "temperature_c": (
        "degC",
        "Controls evapotranspiration and snow/glacier melt contribution; warm humid air "
        "also supports deeper convective cells that produce cloudbursts.",
    ),
    "humidity_pct": (
        "%",
        "Near-saturated air is a precondition for extreme convective rainfall and slows "
        "evaporation from the soil, keeping the catchment primed.",
    ),
    "land_cover": (
        "category",
        "Vegetation and imperviousness set the runoff coefficient. Forest intercepts and "
        "infiltrates rain; urban/bare surfaces shed 70-90 % of it immediately.",
    ),
    "prev_rainfall_history_mm": (
        "mm",
        "Rain in the preceding 7 days ('antecedent moisture'). It is the single best "
        "predictor of how much of today's rain will become runoff.",
    ),
    "latitude": (
        "degrees",
        "Geographical location: latitude/longitude place the site in a rainfall regime "
        "(monsoon belt, Western Ghats, Himalayan front) and let the model learn "
        "location-specific risk.",
    ),
    "longitude": (
        "degrees",
        "See latitude: together they act as a learned spatial prior, similar to a "
        "low-resolution location embedding.",
    ),
    "prediction_window_hr": (
        "hours",
        "Lead time being forecast. A 24 h window is easier to satisfy than a 1 h window, "
        "so the window is a genuine feature, and evaluating per-window is the honest "
        "lead-time analysis.",
    ),
}

DATA_DICTIONARY = [
    ("event_id", "string", "unique row identifier"),
    ("observation_date", "date (YYYY-MM-DD)", "date of the forecast issue time"),
    ("location_name", "string", "hilly station / grid-cell name"),
    ("state", "string", "administrative region of the station"),
    ("latitude", "float", "station latitude (decimal degrees)"),
    ("longitude", "float", "station longitude (decimal degrees)"),
    ("elevation_m", "float", "station elevation (m above sea level)"),
    ("rainfall_intensity_mm_hr", "float", "rainfall rate at issue time (mm/hr)"),
    ("cumulative_rainfall_mm", "float", "rain accumulated over the event window (mm)"),
    ("prev_rainfall_history_mm", "float", "rain in the previous 7 days (mm)"),
    ("soil_moisture_pct", "float", "volumetric soil moisture, top layer (%)"),
    ("slope_deg", "float", "mean terrain slope around the station (degrees)"),
    ("river_proximity_m", "float", "distance to nearest river channel (m)"),
    ("drainage_density_km_per_km2", "float", "channel length per unit area (km/km2)"),
    ("temperature_c", "float", "air temperature (degC)"),
    ("humidity_pct", "float", "relative humidity (%)"),
    ("land_cover", "category", "Forest | Shrubland | Grassland | Agriculture | Barren | Urban"),
    ("prediction_window_hr", "int", "forecast lead-time window: 1, 3, 6, 12 or 24 h"),
    (TARGET, "int (0/1)", "1 = flash flood occurs at this location within the window, else 0"),
    ("data_source", "string", "provenance label; 'PHYSICS-INFORMED SIMULATION' for the dev dataset"),
    ("is_synthetic", "int (0/1)", "1 = simulated row, 0 = real observation"),
]

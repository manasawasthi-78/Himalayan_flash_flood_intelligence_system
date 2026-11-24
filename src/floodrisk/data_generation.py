"""Physics-informed SYNTHETIC data generator -- DEVELOPMENT ONLY.

READ THIS FIRST
---------------
Every row this module produces is **simulated**. It is not a rainfall
observation, not a soil-moisture retrieval and not a recorded flood. It exists so
that the entire pipeline (cleaning -> EDA -> training -> dashboard) can be built,
tested and demonstrated before the real datasets described in
``docs/PROVENANCE.md`` are downloaded.

Every generated row is stamped with ``is_synthetic = 1`` and
``data_source = "PHYSICS-INFORMED SIMULATION"``. Nothing here may be presented as
a real-world observation in a report, paper or hackathon submission.

Why "physics-informed" and not just random?
-------------------------------------------
The label is not drawn independently of the features. We build a latent hazard
index from hydrological reasoning:

    hazard ~ runoff_volume * saturation * runoff_coefficient * terrain * proximity * window

so the data has the correlation structure a real catchment shows (wet soil +
steep slope + close river + urban cover => flood). That makes the dataset a fair
test-bed for the ML methods, while the *numbers* remain fictional.

The generator also injects the kind of mess a real dataset has -- missing values,
duplicate rows, inconsistent category spellings and out-of-range sensor spikes --
so that the cleaning module has something real to do.
"""
from __future__ import annotations

import calendar
import math

import numpy as np
import pandas as pd

from .config import RANDOM_STATE, TARGET

# --------------------------------------------------------------------------- #
# Hilly stations used by the simulation.
# Coordinates/elevations are real place values; the measurements are not.
# --------------------------------------------------------------------------- #
FOREST_MIX = {"Forest": 0.45, "Shrubland": 0.20, "Barren": 0.15,
              "Grassland": 0.12, "Agriculture": 0.08}
VALLEY_MIX = {"Forest": 0.28, "Agriculture": 0.26, "Urban": 0.12,
              "Grassland": 0.18, "Barren": 0.10, "Shrubland": 0.06}
URBAN_MIX = {"Urban": 0.34, "Forest": 0.24, "Agriculture": 0.20,
             "Grassland": 0.12, "Shrubland": 0.10}

LOCATIONS = [
    {"location_name": "Joshimath",     "state": "Uttarakhand",     "lat": 30.555, "lon": 79.564, "elevation_m": 1875, "slope_deg": 27.0, "river_proximity_m": 420,  "drainage_density": 3.40, "wetness": 1.05, "hazard_mult": 1.12, "mix": VALLEY_MIX},
    {"location_name": "Rudraprayag",   "state": "Uttarakhand",     "lat": 30.284, "lon": 78.981, "elevation_m": 895,  "slope_deg": 22.0, "river_proximity_m": 250,  "drainage_density": 3.10, "wetness": 1.10, "hazard_mult": 1.10, "mix": VALLEY_MIX},
    {"location_name": "Nainital",      "state": "Uttarakhand",     "lat": 29.380, "lon": 79.450, "elevation_m": 2084, "slope_deg": 25.0, "river_proximity_m": 900,  "drainage_density": 2.70, "wetness": 1.02, "hazard_mult": 1.02, "mix": URBAN_MIX},
    {"location_name": "Pithoragarh",   "state": "Uttarakhand",     "lat": 29.583, "lon": 80.218, "elevation_m": 1650, "slope_deg": 24.0, "river_proximity_m": 1200, "drainage_density": 2.90, "wetness": 0.95, "hazard_mult": 0.98, "mix": FOREST_MIX},
    {"location_name": "Manali",        "state": "Himachal Pradesh","lat": 32.240, "lon": 77.180, "elevation_m": 2050, "slope_deg": 29.0, "river_proximity_m": 350,  "drainage_density": 3.20, "wetness": 1.00, "hazard_mult": 1.05, "mix": VALLEY_MIX},
    {"location_name": "Shimla",        "state": "Himachal Pradesh","lat": 31.104, "lon": 77.173, "elevation_m": 2276, "slope_deg": 26.0, "river_proximity_m": 1500, "drainage_density": 2.50, "wetness": 1.05, "hazard_mult": 1.01, "mix": URBAN_MIX},
    {"location_name": "Dharamshala",   "state": "Himachal Pradesh","lat": 32.219, "lon": 76.323, "elevation_m": 1457, "slope_deg": 21.0, "river_proximity_m": 700,  "drainage_density": 2.80, "wetness": 1.20, "hazard_mult": 1.04, "mix": FOREST_MIX},
    {"location_name": "Kalpa",         "state": "Himachal Pradesh","lat": 31.530, "lon": 78.430, "elevation_m": 2960, "slope_deg": 33.0, "river_proximity_m": 600,  "drainage_density": 3.00, "wetness": 0.80, "hazard_mult": 1.03, "mix": FOREST_MIX},
    {"location_name": "Munnar",        "state": "Kerala",          "lat": 10.089, "lon": 77.059, "elevation_m": 1530, "slope_deg": 23.0, "river_proximity_m": 550,  "drainage_density": 3.50, "wetness": 1.35, "hazard_mult": 1.06, "mix": FOREST_MIX},
    {"location_name": "Idukki",        "state": "Kerala",          "lat": 9.850,  "lon": 76.970, "elevation_m": 800,  "slope_deg": 19.0, "river_proximity_m": 300,  "drainage_density": 3.60, "wetness": 1.40, "hazard_mult": 1.08, "mix": FOREST_MIX},
    {"location_name": "Wayanad",       "state": "Kerala",          "lat": 11.685, "lon": 76.132, "elevation_m": 800,  "slope_deg": 18.0, "river_proximity_m": 450,  "drainage_density": 3.30, "wetness": 1.45, "hazard_mult": 1.07, "mix": VALLEY_MIX},
    {"location_name": "Cherrapunji",   "state": "Meghalaya",       "lat": 25.270, "lon": 91.730, "elevation_m": 1484, "slope_deg": 30.0, "river_proximity_m": 800,  "drainage_density": 3.80, "wetness": 1.75, "hazard_mult": 1.15, "mix": FOREST_MIX},
    {"location_name": "Aizawl",        "state": "Mizoram",         "lat": 23.730, "lon": 92.720, "elevation_m": 1132, "slope_deg": 28.0, "river_proximity_m": 1000, "drainage_density": 3.40, "wetness": 1.30, "hazard_mult": 1.03, "mix": FOREST_MIX},
    {"location_name": "Darjeeling",    "state": "West Bengal",     "lat": 27.041, "lon": 88.263, "elevation_m": 2042, "slope_deg": 27.0, "river_proximity_m": 1100, "drainage_density": 2.90, "wetness": 1.40, "hazard_mult": 1.05, "mix": URBAN_MIX},
]

# Surface runoff coefficient by land cover (fraction of rain that runs off).
RUNOFF_COEFF = {"Forest": 0.32, "Shrubland": 0.45, "Grassland": 0.50,
                "Agriculture": 0.62, "Barren": 0.70, "Urban": 0.85}

# Month weights: monsoon-dominated sampling (as an operational warning system
# would be), but not monsoon-only, so the model also sees dry-season negatives.
MONTH_PROB = np.array([0.030, 0.030, 0.040, 0.050, 0.060, 0.120,
                       0.190, 0.190, 0.140, 0.080, 0.040, 0.030])
# Seasonal rainfall multiplier (climatological shape of the South Asian monsoon).
SEASON_FACTOR = np.array([0.05, 0.05, 0.08, 0.15, 0.30, 0.85,
                          1.30, 1.25, 0.90, 0.45, 0.15, 0.07])


def generate_synthetic_dataset(
    n_per_location: int = 120,
    seed: int = RANDOM_STATE,
    flood_rate: float = 0.18,
) -> pd.DataFrame:
    """Return a simulated event table for all :data:`LOCATIONS`.

    Parameters
    ----------
    n_per_location : rows generated per station (>= 40 recommended).
    seed           : RNG seed, so the dataset is exactly reproducible.
    flood_rate     : share of positive labels after quantile thresholding.

    Notes
    -----
    * Realism is bought with correlated sampling, not with real measurements.
    * Labels are produced by thresholding a latent hazard index, then ~1.5 % of
      labels are flipped to imitate reporting error (irreducible noise).
    """
    rng = np.random.default_rng(seed)
    month_prob = MONTH_PROB / MONTH_PROB.sum()

    rows: list[dict] = []
    for loc in LOCATIONS:
        cover_names = list(loc["mix"].keys())
        cover_prob = np.array(list(loc["mix"].values()), dtype=float)
        cover_prob /= cover_prob.sum()

        for i in range(n_per_location):
            year = 2015 + (i % 10)
            month = int(rng.choice(np.arange(1, 13), p=month_prob))
            day = int(rng.integers(1, calendar.monthrange(year, month)[1] + 1))
            season = float(SEASON_FACTOR[month - 1])
            wet = loc["wetness"] * (1.0 + 0.00018 * loc["elevation_m"])  # orographic lift

            # --- rainfall ---------------------------------------------------
            intensity = float(rng.gamma(1.6, 2.2) * season * wet)
            intensity = float(np.clip(intensity, 0.0, 180.0))
            duration_hr = float(np.clip(rng.gamma(2.0, 2.5) + 0.5, 0.5, 48.0))
            cumulative = float(np.clip(intensity * duration_hr * rng.uniform(0.60, 1.10),
                                       0.0, 900.0))
            prev_history = float(np.clip(cumulative * rng.uniform(0.30, 1.80)
                                         + rng.gamma(1.2, 4.0), 0.0, 700.0))

            # --- soil & atmosphere ------------------------------------------
            humidity = float(np.clip(55.0 + 22.0 * min(season, 1.3)
                                     + rng.normal(0, 8.0), 22.0, 100.0))
            soil_moisture = float(np.clip(
                16.0 + 0.055 * prev_history + 7.0 * min(season, 1.3)
                + 0.10 * (humidity - 55.0) + rng.normal(0, 4.5), 4.0, 52.0))
            temperature = float(np.clip(
                27.5 - loc["elevation_m"] / 340.0 + 3.0 * min(season, 1.2)
                + rng.normal(0, 2.2), -8.0, 38.0))

            # --- terrain (site level, with local jitter) --------------------
            slope = float(np.clip(loc["slope_deg"] * rng.uniform(0.75, 1.25), 1.0, 55.0))
            elevation = float(np.clip(loc["elevation_m"] * rng.uniform(0.93, 1.07), 100.0, 4200.0))
            river_proximity = float(np.clip(
                loc["river_proximity_m"] * rng.lognormal(0.0, 0.45), 20.0, 9000.0))
            drainage = float(np.clip(loc["drainage_density"] * rng.uniform(0.80, 1.20),
                                     0.3, 8.0))
            land_cover = str(rng.choice(cover_names, p=cover_prob))
            window = int(rng.choice([1, 3, 6, 12, 24], p=[0.18, 0.22, 0.24, 0.20, 0.16]))

            # --- latent hazard index (the "physics") ------------------------
            saturation = float(np.clip((soil_moisture - 12.0) / 38.0, 0.0, 1.0))
            terrain_factor = float(np.clip(0.35 + 0.018 * slope + 0.22 * (drainage - 0.8),
                                           0.20, 1.70))
            proximity = float(math.exp(-river_proximity / 1200.0))
            wetness_term = (0.060 * cumulative + 0.75 * intensity
                            + 0.025 * prev_history)
            hazard = (wetness_term
                      * (0.35 + 0.65 * saturation)
                      * (0.55 + 0.50 * RUNOFF_COEFF[land_cover])
                      * (0.65 + 0.55 * terrain_factor)
                      * (0.60 + 0.50 * proximity))
            # longer lead-time window => easier to satisfy
            hazard *= 0.80 + 0.50 * (math.log2(window) / math.log2(24))
            hazard *= loc["hazard_mult"]
            hazard += float(rng.normal(0.0, 0.35))   # unobserved drivers

            rows.append({
                "event_id": f"SIM-{loc['location_name'][:4].upper()}-{year}-{i:04d}",
                "observation_date": f"{year:04d}-{month:02d}-{day:02d}",
                "location_name": loc["location_name"],
                "state": loc["state"],
                "latitude": round(loc["lat"] + float(rng.normal(0, 0.004)), 5),
                "longitude": round(loc["lon"] + float(rng.normal(0, 0.004)), 5),
                "elevation_m": round(elevation, 1),
                "rainfall_intensity_mm_hr": round(intensity, 2),
                "cumulative_rainfall_mm": round(cumulative, 1),
                "prev_rainfall_history_mm": round(prev_history, 1),
                "soil_moisture_pct": round(soil_moisture, 1),
                "slope_deg": round(slope, 1),
                "river_proximity_m": round(river_proximity, 0),
                "drainage_density_km_per_km2": round(drainage, 2),
                "temperature_c": round(temperature, 1),
                "humidity_pct": round(humidity, 1),
                "land_cover": land_cover,
                "prediction_window_hr": window,
                "month": month,
                "year": year,
                "_hazard": hazard,          # kept for the report, dropped before training
            })

    df = pd.DataFrame(rows)

    # --- labels: threshold the hazard at the requested positive rate --------
    cut = float(df["_hazard"].quantile(1.0 - flood_rate))
    df[TARGET] = (df["_hazard"] > cut).astype(int)

    # ~1.5 % label flips imitate reporting/label error -> irreducible error.
    flip_idx = rng.choice(df.index, size=int(0.015 * len(df)), replace=False)
    df.loc[flip_idx, TARGET] = 1 - df.loc[flip_idx, TARGET]

    df["data_source"] = "PHYSICS-INFORMED SIMULATION"
    df["is_synthetic"] = 1

    # --- inject realistic dirt so cleaning has work to do -------------------
    df = _inject_data_quality_issues(df, rng)

    return df.drop(columns=["_hazard"]).sort_values(
        ["observation_date", "location_name"]).reset_index(drop=True)


def _inject_data_quality_issues(df: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Add missing values, duplicates, messy categories and sensor spikes."""
    df = df.copy()

    # 1) Missing values (sensor dropouts / unrecorded station logs).
    missing_plan = {
        "soil_moisture_pct": 0.035,
        "humidity_pct": 0.025,
        "temperature_c": 0.020,
        "drainage_density_km_per_km2": 0.015,
        "river_proximity_m": 0.012,
        "prev_rainfall_history_mm": 0.010,
    }
    for col, share in missing_plan.items():
        idx = rng.choice(df.index, size=int(share * len(df)), replace=False)
        df.loc[idx, col] = np.nan

    # 2) Inconsistent category spellings ("Forest", "forest ", "FOREST", "forestry").
    variants = {"Forest": ["forest", "FOREST", "Forest ", "forestry"],
                "Urban": ["urban", "URBAN "],
                "Agriculture": ["agriculture", "Agri"],
                "Barren": ["barren", "Barren land"],
                "Grassland": ["grassland", "Grass land"],
                "Shrubland": ["shrubland", "Shrub land"]}
    idx = rng.choice(df.index, size=int(0.025 * len(df)), replace=False)
    for i in idx:
        base = df.at[i, "land_cover"]
        df.at[i, "land_cover"] = str(rng.choice(variants[base]))

    # 3) Physically impossible sensor spikes (calibration failures).
    n_spike = int(0.012 * len(df))
    idx = rng.choice(df.index, size=n_spike, replace=False)
    half = n_spike // 2
    df.loc[idx[:half], "soil_moisture_pct"] = rng.uniform(101, 145, size=half)
    df.loc[idx[half:], "river_proximity_m"] = -rng.uniform(5, 90, size=n_spike - half)

    # 4) Duplicate rows (same event exported twice from two merges).
    dup = df.sample(frac=0.010, random_state=int(rng.integers(0, 10_000)))
    df = pd.concat([df, dup], ignore_index=True)

    return df


def locations_frame() -> pd.DataFrame:
    """Station reference table used by the dashboard map."""
    return pd.DataFrame([{
        "location_name": loc["location_name"],
        "state": loc["state"],
        "latitude": loc["lat"],
        "longitude": loc["lon"],
        "elevation_m": loc["elevation_m"],
        "slope_deg": loc["slope_deg"],
        "river_proximity_m": loc["river_proximity_m"],
        "drainage_density_km_per_km2": loc["drainage_density"],
    } for loc in LOCATIONS])

"""Genuine public data sources, and how to merge them into the model schema.

This module contains **no fake data**. It documents the real datasets a
student/team must download, provides a validated canonical template, and gives
the adapters that standardise an external CSV into the schema this project
trains on.

Honest summary
--------------
There is **no single public dataset** containing rainfall, soil moisture, slope,
elevation, river distance, drainage density and a flood/no-flood label at
(location, time-window) resolution. Such a table is *built* by joining:

    rainfall      x  soil moisture  x  static terrain  x  flood-event labels

The join is a spatial-temporal merge: for each flood event (or non-event day) we
take the rainfall at the event's grid cell on that day, the soil moisture at that
cell, and the terrain attributes of that cell. Positives come from event
catalogues; negatives are days/cells with no recorded event.

Every source below is free and citable.
"""
from __future__ import annotations

import pandas as pd

from .config import DATA_REFERENCE, NUMERIC_FEATURES, CATEGORICAL_FEATURES, TARGET

# --------------------------------------------------------------------------- #
# Catalogue of genuine sources
# --------------------------------------------------------------------------- #
DATA_SOURCES = [
    {
        "variable": "Rainfall (gridded, daily)",
        "dataset": "IMD 0.25 deg daily gridded rainfall, 1901-present",
        "provider": "India Meteorological Department, Pune",
        "url": "https://imdpune.gov.in/cmpg/Griddata/Rainfall_25_Bin.html",
        "resolution": "0.25 deg (~25 km), daily, 135x129 grid over India",
        "format": "yearly binary .grd (Fortran direct access), 1 value/grid/day",
        "use_for": "rainfall_intensity_mm_hr, cumulative_rainfall_mm, prev_rainfall_history_mm",
        "license": "Free for research/education with IMD acknowledgement",
    },
    {
        "variable": "Rainfall (satellite, sub-daily)",
        "dataset": "NASA GPM IMERG Final/Late Run (V07)",
        "provider": "NASA GSFC / JAXA, via GES DISC",
        "url": "https://gpm.nasa.gov/data",
        "resolution": "0.1 deg, 30 min (half-hourly), global",
        "format": "NetCDF4 / HDF5",
        "use_for": "rainfall_intensity_mm_hr (true intensity, not a daily average)",
        "license": "Open, NASA open data policy",
    },
    {
        "variable": "Soil moisture",
        "dataset": "C3S / ESA CCI satellite soil moisture (COMBINED product)",
        "provider": "Copernicus Climate Change Service (CDS)",
        "url": "https://cds.climate.copernicus.eu/datasets/satellite-soil-moisture",
        "resolution": "0.25 deg, daily, 1978-present",
        "format": "NetCDF",
        "use_for": "soil_moisture_pct (convert volumetric m3/m3 to % saturation)",
        "license": "Copernicus licence (free, attribution)",
    },
    {
        "variable": "Terrain: elevation, slope",
        "dataset": "SRTM 1-arcsecond (30 m) / Copernicus DEM GLO-30",
        "provider": "NASA/USGS EarthExplorer; Copernicus Data Space",
        "url": "https://earthexplorer.usgs.gov/",
        "resolution": "30 m",
        "format": "GeoTIFF",
        "use_for": "elevation_m, slope_deg (slope from DEM gradient, see recipe)",
        "license": "Public domain / open",
    },
    {
        "variable": "Drainage network",
        "dataset": "HydroSHEDS HydroRIVERS + flow accumulation",
        "provider": "WWF / USGS",
        "url": "https://www.hydrosheds.org/products/hydrorivers",
        "resolution": "15 arc-second vector lines",
        "format": "Shapefile / GeoPackage",
        "use_for": "river_proximity_m (distance to nearest river), "
                    "drainage_density_km_per_km2 (channel length / basin area)",
        "license": "Free with attribution, non-commercial clause",
    },
    {
        "variable": "Land cover",
        "dataset": "ESA WorldCover 10 m (2020/2021) or MODIS MCD12Q1",
        "provider": "ESA / NASA LP DAAC",
        "url": "https://esa-worldcover.org/en",
        "resolution": "10 m / 500 m",
        "format": "GeoTIFF (class codes -> Forest, Shrubland, Grassland, "
                  "Agriculture, Barren, Urban)",
        "use_for": "land_cover",
        "license": "CC BY 4.0",
    },
    {
        "variable": "Temperature, humidity",
        "dataset": "ERA5-Land hourly reanalysis (2m temperature, relative humidity)",
        "provider": "ECMWF / Copernicus CDS",
        "url": "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land",
        "resolution": "0.1 deg, hourly, 1950-present",
        "format": "NetCDF / GRIB",
        "use_for": "temperature_c, humidity_pct",
        "license": "Copernicus licence",
    },
    {
        "variable": "Flood event labels (THE TARGET)",
        "dataset": "Global Flood Database v1 (913 events, 2000-2018)",
        "provider": "Cloud to Street / Dartmouth Flood Observatory",
        "url": "https://developers.google.com/earth-engine/datasets/catalog/GLOBAL_FLOOD_DB_MODIS_EVENTS_V1",
        "resolution": "250 m flood maps, event-level metadata",
        "format": "GeoTIFF + CSV metadata (Earth Engine collection)",
        "use_for": f"{TARGET} = 1 for a grid cell on days inside a mapped flood extent",
        "license": "Open (see Tellman et al., Nature 2021)",
    },
    {
        "variable": "Flood event catalogue (India / global)",
        "dataset": "Dartmouth Flood Observatory event list; EM-DAT; GFID",
        "provider": "DFO / CRED / USGS",
        "url": "https://floodobservatory.colorado.edu/",
        "resolution": "event records with dates, coordinates, deaths, damage",
        "format": "CSV / Excel",
        "use_for": f"{TARGET} = 1 for recorded events; negatives = quiet days",
        "license": "Free for research (EM-DAT requires academic registration)",
    },
]

# --------------------------------------------------------------------------- #
# Canonical schema helpers
# --------------------------------------------------------------------------- #
CANONICAL_COLUMNS = (["event_id", "observation_date", "location_name", "state",
                      "latitude", "longitude"] + NUMERIC_FEATURES
                     + CATEGORICAL_FEATURES + [TARGET, "data_source"])


def write_canonical_template(path=None) -> str:
    """Write an empty CSV with the exact schema a real dataset must provide."""
    path = path or (DATA_REFERENCE / "canonical_schema_template.csv")
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(columns=CANONICAL_COLUMNS).to_csv(path, index=False)
    return str(path)


def validate_canonical_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """Check a real dataset before training on it.

    Returns a per-column report: present?, dtype ok?, missing share, and the
    number of rows outside the physical bounds. Use this to decide whether a
    merge produced a usable table -- it is the gate between "raw download" and
    "training data".
    """
    from .config import PHYSICAL_BOUNDS

    rows = []
    for col in CANONICAL_COLUMNS:
        present = col in df.columns
        series = df[col] if present else pd.Series(dtype=float)
        out_of_range = 0
        if present and col in PHYSICAL_BOUNDS:
            numeric = pd.to_numeric(series, errors="coerce")
            low, high = PHYSICAL_BOUNDS[col]
            out_of_range = int(((numeric < low) | (numeric > high)).sum())
        rows.append({
            "column": col,
            "present": present,
            "dtype": str(series.dtype) if present else "-",
            "missing_pct": round(float(series.isna().mean() * 100), 2) if present else 100.0,
            "out_of_range": out_of_range,
        })
    report = pd.DataFrame(rows)
    report["status"] = report.apply(
        lambda r: "MISSING" if not r["present"]
        else ("CHECK" if (r["missing_pct"] > 40 or r["out_of_range"] > 0) else "OK"), axis=1)
    return report


def standardise_real_frame(df: pd.DataFrame, column_map: dict[str, str]) -> pd.DataFrame:
    """Rename an external CSV's columns onto this project's schema.

    ``column_map`` maps *your file's* header -> *this project's* column name, e.g.
    ``{"RF": "cumulative_rainfall_mm", "SM": "soil_moisture_pct"}``.
    Missing engineered-only inputs (drainage density, 7-day history) can be left
    out; the pipeline imputes them, but note the loss of information in the report.
    """
    out = df.rename(columns=column_map).copy()
    if "land_cover" in out.columns:
        from .preprocessing import clean_land_cover
        out["land_cover"] = clean_land_cover(out["land_cover"])
    if "data_source" not in out.columns:
        out["data_source"] = "REAL OBSERVATION (merged public datasets)"
    if "is_synthetic" not in out.columns:
        out["is_synthetic"] = 0
    return out


def merge_recipe() -> str:
    """The exact, reproducible steps to build the real dataset."""
    return """
REAL-DATA MERGE RECIPE  (creates data/raw/flood_risk_real.csv)

STEP 0 - Choose the study area
    Hilly districts of India, e.g. Uttarakhand (Chamoli, Rudraprayag, Pithoragarh),
    Himachal Pradesh (Kullu, Mandi, Shimla), Kerala (Idukki, Wayanad),
    Meghalaya (Cherrapunji). All of these appear in the DFO/EM-DAT catalogues.

STEP 1 - Build the label table (positives)
    a. Download the Dartmouth Flood Observatory event list (CSV) and/or the
       Global Flood Database metadata. Keep events whose coordinates fall in the
       study area between 2000 and 2023.
    b. For each event: (lat, lon, start_date, end_date, severity).
    c. Positive samples: for each event, take the 1/3/6/12/24 h window ending at
       the reported peak, for the grid cell containing the event (and, optionally,
       its 8 neighbours -> more positives, correlated samples, state this).
    d. Negative samples: the same grid cells on randomly chosen non-event days in
       the same months (season-matched negatives). This is what stops the model
       from learning "monsoon = flood" and nothing else.
    e. Target prevalence: keep negatives:positives around 4:1 to 6:1.

STEP 2 - Join rainfall (IMD 0.25 deg binary OR GPM IMERG NetCDF)
    - IMD: read the yearly .grd with numpy.frombuffer(dtype='<f4'), reshape to
      (days, 129, 135), index [lat_index, lon_index] where
      lat_index = round((lat - 6.5)/0.25), lon_index = round((lon - 66.5)/0.25).
    - rainfall_intensity_mm_hr : IMERG 30-min rate, max over the window.
    - cumulative_rainfall_mm   : sum over the window.
    - prev_rainfall_history_mm : sum of the 7 days BEFORE the window starts
      (never include the window itself -- that would be leakage).

STEP 3 - Join soil moisture (C3S COMBINED, 0.25 deg)
    - Volumetric (m3/m3) -> % volumetric: multiply by 100.
    - Use the value at the window start (antecedent state), never an average that
      includes the event itself.

STEP 4 - Join static terrain (one row per grid cell, join on cell id)
    - elevation_m : SRTM/Copernicus DEM value at the cell centre.
    - slope_deg   : gradient of the DEM in degrees,
                    slope = degrees(arctan(sqrt((dz/dx)^2 + (dz/dy)^2)))
                    with dx, dy in metres (use the projected CRS, not degrees).
    - river_proximity_m : distance from the cell centre to the nearest HydroRIVERS
                    line (GeoPandas .distance, projected CRS).
    - drainage_density_km_per_km2 : total river length in the basin / basin area.

STEP 5 - Join meteorology and land cover
    - temperature_c, humidity_pct : ERA5-Land at the window start.
    - land_cover : ESA WorldCover class at the cell centre, mapped to the six
      canonical classes used here.

STEP 6 - Validate and train
    python scripts/build_dataset.py --validate data/raw/flood_risk_real.csv
    python scripts/run_training.py --data data/raw/flood_risk_real.csv
    The pipeline is dataset-agnostic: only the schema matters.

LEAKAGE CHECKLIST (do this before believing any score)
    [ ] No feature is computed from data at or after the event peak.
    [ ] 7-day history window ends before the forecast window starts.
    [ ] Terrain is static -> cannot leak, but verify the cell id join.
    [ ] Negatives are season-matched, not random days across the year.
    [ ] Train/test split is by DATE or by CATCHMENT, not by random row, if you
        want to claim transferability to an unseen catchment.
"""

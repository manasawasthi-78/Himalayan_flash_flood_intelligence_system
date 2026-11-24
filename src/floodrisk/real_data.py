"""Real-world data integration: sources, labelled-dataset design, validation.

This module is the bridge between the simulated development dataset and genuine
observations. It contains **no fabricated data**: it documents real products,
defines the exact schema a real dataset must satisfy, validates such a dataset,
and provides the spatial/temporal splitters needed to test generalisation.

Everything here is importable and testable without downloading anything:

    from floodrisk.real_data import SOURCES, LABEL_SPEC, validate_labeled_dataset
    from floodrisk.real_data import spatial_group_splits, temporal_split

Design principle
----------------
A flash-flood training row is a tuple

    (location, timestamp, lead_time) -> {features} -> flood_within_window

and it is built by a **spatial-temporal join**: rainfall and soil moisture come
from grids, terrain from a DEM, and the label from an event catalogue. No single
public product provides all of it, which is why the join is documented explicitly
and every assumption is stated.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .config import CATEGORICAL_FEATURES, NUMERIC_FEATURES, PHYSICAL_BOUNDS, TARGET

# --------------------------------------------------------------------------- #
# Source catalogue (verified against provider documentation)
# --------------------------------------------------------------------------- #
SOURCES: dict[str, dict] = {
    "gpm_imerg": {
        "name": "NASA GPM IMERG V07 (Integrated Multi-satellitE Retrievals for GPM)",
        "provider": "NASA GSFC / JAXA — distributed by GES DISC and PPS",
        "url": "https://gpm.nasa.gov/data/directory",
        "archive": "https://disc.gsfc.nasa.gov/datasets?keywords=gpm%20imerg%2007",
        "variables": ["precipitation rate (mm/hr)", "precipitation (mm) per half hour"],
        "spatial_resolution": "0.1 deg x 0.1 deg (~10 km)",
        "temporal_resolution": "30 minutes",
        "coverage": "global (90N-90S), January 1998 - present (V07)",
        "latency": {"Early": "~4 hours", "Late": "~14 hours", "Final": "~3.5 months"},
        "format": "HDF5 / NetCDF4 (half-hourly granules, daily and monthly accumulations)",
        "access": (
            "Free Earthdata login (registration is free, automatic, online). "
            "Download via GES DISC (https://disc.gsfc.nasa.gov) with wget/curl after "
            "creating ~/.netrc, or via the `earthaccess` Python package: "
            "`import earthaccess; earthaccess.login(); earthaccess.download(..., 'data/raw/gpm')`."
        ),
        "licence": "NASA open data policy — free, no restriction on reuse; cite the product and ATBD.",
        "used_for": [
            "rainfall_intensity_mm_hr (max half-hourly rate over the window)",
            "cumulative_rainfall_mm (sum over the window)",
            "prev_rainfall_history_mm (sum over the 7 days BEFORE the window)",
        ],
        "limitations": [
            "Satellite retrieval, not a gauge: over mountainous terrain it can under- or "
            "over-estimate orographic rainfall; the Final run is gauge-adjusted over land, "
            "the Early run is not.",
            "0.1 deg (~10 km) smooths the convective cell that actually causes a flash flood; "
            "a 10 km cell may average a cloudburst down to a moderate rate.",
            "Early/Late runs are revisable — a 'live' warning built on them is not "
            "reproducible months later unless you archive the exact granules used.",
            "Frozen-surface screening changes between versions (V06 vs V07), so mixing "
            "versions in one training set introduces an artefact.",
        ],
    },
    "srtm": {
        "name": "NASA SRTM 1 arc-second global digital elevation model (SRTMGL1 v3)",
        "provider": "NASA / USGS (originally flown on Space Shuttle Endeavour, 2000)",
        "url": "https://earthexplorer.usgs.gov/",
        "archive": "https://lpdaac.usgs.gov/products/srtmgl1v003/",
        "variables": ["elevation (m)", "derived: slope (deg), aspect, curvature"],
        "spatial_resolution": "1 arc-second (~30 m) global; 3 arc-second (~90 m) outside 60N-56S",
        "temporal_resolution": "static (single acquisition epoch, February 2000)",
        "coverage": "56S-60N for 30 m",
        "latency": "not applicable (archive product)",
        "format": "GeoTIFF / HGT tiles, 1 deg x 1 deg",
        "access": (
            "USGS EarthExplorer (free account) or LP DAAC; bulk download with "
            "`earthexplorer`/`earthaccess`, or the `srtm`/`elevation` Python helpers. "
            "Alternative: Copernicus DEM GLO-30 via https://dataspace.copernicus.eu."
        ),
        "licence": "Public domain (NASA/USGS). No restrictions; attribution appreciated.",
        "used_for": ["elevation_m", "slope_deg"],
        "limitations": [
            "Single epoch (2000): no information about land-cover change or channel incision since.",
            "Radar DEM: absolute vertical error ~5-10 m, larger under dense canopy and in "
            "steep shadowed terrain; slope computed from a noisy DEM is biased high on cliffs.",
            "Voids (radar shadow/layover) in steep Himalayan valleys require filling "
            "(e.g. SRTM void-filled v4.1, or Copernicus GLO-30).",
            "Slope must be computed in a projected CRS in metres — computing a gradient on "
            "degrees of latitude/longitude produces a meaningless, latitude-dependent slope.",
            "Static terrain cannot explain event-to-event variation; it only modulates risk.",
        ],
    },
    "esa_cci_sm": {
        "name": "ESA CCI Soil Moisture (also distributed as C3S satellite soil moisture)",
        "provider": "ESA Climate Change Initiative / Copernicus Climate Change Service (CDS)",
        "url": "https://climate.esa.int/en/projects/soil-moisture/",
        "archive": "https://cds.climate.copernicus.eu/datasets/satellite-soil-moisture",
        "variables": ["surface soil moisture (m3/m3 or % saturation)", "root-zone soil moisture"],
        "spatial_resolution": "0.25 deg x 0.25 deg (~25 km)",
        "temporal_resolution": "daily (also 10-daily and monthly aggregations)",
        "coverage": "global, November 1978 - present (v09.2 extends to end-2024)",
        "latency": "interim CDR updated ~every 10 days; full CDR annually",
        "format": "NetCDF",
        "access": (
            "Free CDS account -> accept the dataset licence -> download via the web form or "
            "the `cdsapi` client (`pip install cdsapi`, then `c.retrieve('satellite-soil-moisture', ...)`)."
        ),
        "licence": "Copernicus / ESA CCI: free and open, attribution required ('generated using "
                   "data processed by ESA CCI SM / Copernicus Climate Change Service').",
        "used_for": ["soil_moisture_pct (convert volumetric m3/m3 to % by x100)"],
        "limitations": [
            "Retrieval depth is a thin surface layer (top ~2-5 cm), not the root zone that "
            "controls runoff generation; it is a proxy for catchment wetness, not a measurement of it.",
            "Dense vegetation, forest canopy and mountainous relief degrade the microwave signal; "
            "values over Himalayan forest are the least reliable of the whole product.",
            "Radio-frequency interference and frozen soil cause gaps and outliers — mask them, "
            "do not impute them as if they were dry soil.",
            "0.25 deg (~25 km) is coarser than a hilly catchment: one cell mixes valley and ridge.",
            "Different sensor eras have different skill; do not assume a constant error "
            "variance across 1978-2024.",
        ],
    },
    "global_flood_db": {
        "name": "Global Flood Database v1 (GFD)",
        "provider": "Cloud to Street + Dartmouth Flood Observatory (Tellman et al., 2021)",
        "url": "https://global-flood-database.cloudtostreet.info/",
        "archive": "https://developers.google.com/earth-engine/datasets/catalog/GLOBAL_FLOOD_DB_MODIS_EVENTS_V1",
        "variables": ["flood extent masks", "event start/end dates", "event metadata (DFO id, country)"],
        "spatial_resolution": "250 m (MODIS)",
        "temporal_resolution": "event-based, 2000-2018 (913 events)",
        "coverage": "global, but only events large enough to be mapped by MODIS",
        "latency": "not applicable (archive product)",
        "format": "GeoTIFF flood maps + CSV metadata; Earth Engine ImageCollection",
        "access": (
            "Earth Engine collection GLOBAL_FLOOD_DB/MODIS_EVENTS/V1 (free EE account), or "
            "bulk GeoTIFF from the public GCS bucket: "
            "`gsutil -m cp -r gs://gfd_v1_4 /local/dir`. Metadata CSV from the project portal."
        ),
        "licence": "Open for research and non-commercial use with attribution to Cloud to Street / "
                   "DFO and citation of Tellman et al. (2021), Nature 596:80-86.",
        "used_for": [f"{TARGET} = 1 for cells/days inside a mapped flood extent"],
        "limitations": [
            "MODIS at 250 m misses small, short-lived flash floods — precisely the events this "
            "project targets. Small hilly catchments are systematically under-detected.",
            "Cloud cover during the flood peak causes missing observations; the mapped extent "
            "can under-represent the true peak inundation.",
            "Coverage ends in 2018, so recent events (Kerala 2018 is marginal; 2019-2024 events "
            "are absent) must come from DFO/EM-DAT instead.",
            "It maps *inundation extent*, not impact: a cell inside the extent is a positive, "
            "but a flooded road in a cell with no population may never have been reported.",
            "Event catalogue dates are day-resolution, while the model's window is hours; the "
            "label inherits that temporal uncertainty.",
        ],
    },
    "imd_rainfall": {
        "name": "IMD 0.25 deg daily gridded rainfall over India",
        "provider": "India Meteorological Department, Pune (Climate Monitoring and Prediction Group)",
        "url": "https://imdpune.gov.in/cmpg/Griddata/Rainfall_25_Bin.html",
        "variables": ["daily rainfall (mm)"],
        "spatial_resolution": "0.25 deg (~25 km), 135 x 129 grid",
        "temporal_resolution": "daily, 1901 - present",
        "coverage": "Indian land region (6.5N-38.5E grid definition)",
        "latency": "near real-time and archived yearly files",
        "format": "yearly binary .grd (Fortran direct-access, little-endian float32)",
        "access": (
            "Direct download from the IMD page (no login). Read with "
            "`np.frombuffer(open(f,'rb').read(), dtype='<f4').reshape(days, 129, 135)`; "
            "grid index: `lat_i = round((lat-6.5)/0.25)`, `lon_i = round((lon-66.5)/0.25)`."
        ),
        "licence": "Free for research and education with IMD acknowledgement; not for commercial resale.",
        "used_for": ["cumulative_rainfall_mm", "prev_rainfall_history_mm (better gauge basis than IMERG)"],
        "limitations": [
            "Gauge-interpolated: in the high Himalaya the gauge network is sparse, so values "
            "are largely interpolated, not observed.",
            "Daily accumulation hides the sub-daily burst that triggers a flash flood — pair it "
            "with IMERG for intensity.",
            "Grid definition and units must be handled explicitly; a mis-indexed grid silently "
            "shifts every rainfall value by tens of kilometres.",
        ],
    },
    "hydrosheds": {
        "name": "HydroSHEDS HydroRIVERS + flow accumulation",
        "provider": "WWF / USGS",
        "url": "https://www.hydrosheds.org/products/hydrorivers",
        "variables": ["river network lines", "flow accumulation", "basin boundaries"],
        "spatial_resolution": "15 arc-second vector (~500 m)",
        "temporal_resolution": "static",
        "coverage": "global",
        "format": "Shapefile / GeoPackage",
        "access": "Free download after accepting the licence; or via the `geodatasets`/manual GIS workflow.",
        "licence": "Free with attribution; non-commercial clause — check before any commercial use.",
        "used_for": ["river_proximity_m (distance to nearest river line)",
                     "drainage_density_km_per_km2 (channel length / basin area)"],
        "limitations": [
            "Derived from a 2000-era DEM: it does not include channels smaller than the "
            "source resolution (the ephemeral gullies that actually flash-flood a hillside).",
            "Distance-to-river must be computed in a projected CRS (metres), not degrees.",
            "Drainage density is scale-dependent: state the basin area you divided by.",
        ],
    },
    "worldcover": {
        "name": "ESA WorldCover 10 m",
        "provider": "ESA",
        "url": "https://esa-worldcover.org/en",
        "variables": ["land-cover class (11 classes)"],
        "spatial_resolution": "10 m",
        "temporal_resolution": "2020 and 2021 epochs (static snapshots)",
        "coverage": "global",
        "format": "GeoTIFF tiles, 3 x 3 deg",
        "access": "Free download (AWS open data / Terrascope); Earth Engine collection ESA/WorldCover/v200.",
        "licence": "CC BY 4.0 — attribution required.",
        "used_for": ["land_cover (mapped to Forest / Shrubland / Grassland / Agriculture / Barren / Urban)"],
        "limitations": [
            "Single epoch: it cannot represent the land-cover change (construction, deforestation) "
            "that alters runoff between 2000 and 2024.",
            "10 m pixels must be aggregated to the rainfall cell; the choice of aggregation "
            "(majority vs fraction-urban) changes the runoff coefficient materially.",
            "Class confusion between shrubland/grassland/barren is common in high-altitude terrain.",
        ],
    },
    "era5_land": {
        "name": "ERA5-Land hourly reanalysis",
        "provider": "ECMWF / Copernicus Climate Change Service",
        "url": "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land",
        "variables": ["2 m temperature", "2 m dewpoint (-> relative humidity)", "skin temperature"],
        "spatial_resolution": "0.1 deg (~9 km)",
        "temporal_resolution": "hourly, 1950 - present",
        "coverage": "global land",
        "format": "NetCDF / GRIB",
        "access": "Free CDS account + `cdsapi` (dataset 'reanalysis-era5-land').",
        "licence": "Copernicus licence: free, attribution required.",
        "used_for": ["temperature_c", "humidity_pct (derived from dewpoint and temperature)"],
        "limitations": [
            "Model reanalysis, not observation: in complex terrain it smooths valley inversions "
            "and underestimates local extremes.",
            "Humidity must be derived (Magnus formula from T and Td) — the product stores dewpoint.",
            "0.1 deg grid is much coarser than a hilly catchment.",
        ],
    },
}

# --------------------------------------------------------------------------- #
# Labelled dataset design
# --------------------------------------------------------------------------- #
LABEL_SPEC = {
    "unit_of_observation": "(grid cell or station, issue time, lead-time window)",
    "label": TARGET,
    "definition": (
        "1 if a flood event is recorded at the location within [issue_time, issue_time + window], "
        "else 0. A flood is 'recorded' if the cell falls inside a mapped GFD extent or inside a "
        "DFO/EM-DAT event buffer on that date."
    ),
    "positive_sampling": (
        "For each catalogued event: take its coordinates and peak date; emit one row per lead "
        "window (1, 3, 6, 12, 24 h) ending at the peak, using the forcing at the START of the window."
    ),
    "negative_sampling": (
        "Same cells, SEASON-MATCHED quiet days: same calendar months, no recorded event within "
        "+/- 3 days, target ratio 4:1 to 6:1 negatives:positives."
    ),
    "why_season_matched": (
        "Random all-year negatives let the model learn 'monsoon = flood' from the month alone, "
        "inflating AUC without any hydrological skill."
    ),
    "leakage_rules": [
        "All features are measured at or before the issue time; nothing from inside the window.",
        "prev_rainfall_history_mm ends strictly before issue_time.",
        "Soil moisture is the state at issue_time, never an average over the event.",
        "Terrain is static, joined on a stable cell id.",
        "The split is by station/catchment or by year — never random rows — for any "
        "generalisation claim.",
    ],
    "required_columns": (
        ["event_id", "observation_date", "location_name", "state", "latitude", "longitude"]
        + NUMERIC_FEATURES + CATEGORICAL_FEATURES + [TARGET, "data_source"]
    ),
}


@dataclass
class DatasetSpec:
    """A concrete, fillable specification of the target dataset."""

    study_area: str = "Hilly districts of India (Uttarakhand, Himachal Pradesh, Kerala, Meghalaya, Mizoram, West Bengal)"
    time_range: tuple[int, int] = (2001, 2018)
    cell_degrees: float = 0.25
    lead_windows_hr: tuple[int, ...] = (1, 3, 6, 12, 24)
    negatives_per_positive: float = 5.0
    sources: list[str] = field(default_factory=lambda: [
        "gpm_imerg", "imd_rainfall", "esa_cci_sm", "srtm",
        "hydrosheds", "worldcover", "era5_land", "global_flood_db",
    ])

    def describe(self) -> str:
        return (
            f"Study area : {self.study_area}\n"
            f"Period     : {self.time_range[0]}-{self.time_range[1]}\n"
            f"Grid       : {self.cell_degrees} deg cells\n"
            f"Windows    : {', '.join(str(w) + ' h' for w in self.lead_windows_hr)}\n"
            f"Balance    : {self.negatives_per_positive:.0f} negatives per positive\n"
            f"Sources    : {', '.join(self.sources)}"
        )


def sources_markdown() -> str:
    """Render the catalogue as a markdown section for the report/docs."""
    lines = []
    for key, s in SOURCES.items():
        lines += [
            f"### {s['name']}",
            "",
            f"| Field | Value |",
            f"|---|---|",
            f"| Provider | {s['provider']} |",
            f"| Portal | {s['url']} |",
            f"| Archive | {s['archive']} |",
            f"| Spatial resolution | {s['spatial_resolution']} |",
            f"| Temporal resolution | {s['temporal_resolution']} |",
            f"| Coverage | {s['coverage']} |",
            f"| Latency | {s['latency'] if isinstance(s['latency'], str) else '; '.join(f'{k}: {v}' for k, v in s['latency'].items())} |",
            f"| Format | {s['format']} |",
            f"| Licence | {s['licence']} |",
            f"| Used for | {', '.join(s['used_for'])} |",
            "",
            f"**Download.** {s['access']}",
            "",
            "**Limitations to state in the report.**",
            "",
        ]
        lines += [f"- {lim}" for lim in s["limitations"]]
        lines += ["", f"*(key: `{key}`)*", ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Validation of a real labelled dataset
# --------------------------------------------------------------------------- #
def validate_labeled_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """Audit a candidate real dataset against the schema and the leakage rules.

    Returns one row per check with a PASS / WARN / FAIL status, so it can be run
    as a gate before training on real data.
    """
    required = LABEL_SPEC["required_columns"]
    checks: list[dict] = []

    def add(name: str, status: str, detail: str) -> None:
        checks.append({"check": name, "status": status, "detail": detail})

    missing_cols = [c for c in required if c not in df.columns]
    add("schema: required columns", "PASS" if not missing_cols else "FAIL",
        "all present" if not missing_cols else f"missing {missing_cols}")

    if TARGET in df.columns:
        rate = float(pd.to_numeric(df[TARGET], errors="coerce").mean())
        status = "PASS" if 0.02 <= rate <= 0.50 else "WARN"
        add("label balance", status,
            f"positive rate {rate:.3f} (expected 0.02-0.50; extreme imbalance hurts recall)")
    else:
        add("label balance", "FAIL", "target column absent")

    n = len(df)
    dup = int(df.duplicated().sum())
    add("duplicate rows", "PASS" if dup == 0 else "FAIL", f"{dup} duplicates of {n} rows")

    for col in NUMERIC_FEATURES:
        if col not in df.columns:
            continue
        s = pd.to_numeric(df[col], errors="coerce")
        low, high = PHYSICAL_BOUNDS[col]
        bad = int(((s < low) | (s > high)).sum())
        add(f"bounds: {col}", "PASS" if bad == 0 else "WARN",
            f"{bad} values outside [{low}, {high}]")

    miss = df[[c for c in required if c in df.columns]].isna().mean()
    worst = miss.sort_values(ascending=False).head(3)
    add("missing values", "PASS" if worst.max() < 0.30 else "WARN",
        "; ".join(f"{k}={v:.1%}" for k, v in worst.items()))

    if "observation_date" in df.columns:
        dates = pd.to_datetime(df["observation_date"], errors="coerce")
        span = (dates.max() - dates.min()).days if dates.notna().any() else 0
        add("time span", "PASS" if span > 365 * 2 else "WARN", f"{span} days")
    if "location_name" in df.columns:
        k = df["location_name"].nunique()
        add("spatial units", "PASS" if k >= 5 else "WARN", f"{k} distinct locations")

    # Two flavours of leakage that a schema check cannot see.
    if TARGET in df.columns and "observation_date" in df.columns:
        d = pd.to_datetime(df["observation_date"], errors="coerce")
        add("temporal split possible", "PASS" if d.notna().any() else "WARN",
            "dates parse; use temporal_split() for a generalisation test")
    add("leakage: label in feature list", "PASS" if TARGET not in NUMERIC_FEATURES else "FAIL",
        "target is not a feature")

    if "data_source" in df.columns:
        srcs = sorted(df["data_source"].astype(str).unique().tolist())
        synthetic = any("SIMULAT" in s.upper() for s in srcs)
        add("provenance labelled", "PASS" if not synthetic else "FAIL",
            f"{len(srcs)} source tag(s): {srcs[:3]}{'...' if len(srcs) > 3 else ''}"
            + (" — simulated rows present, do not present as real" if synthetic else ""))
    else:
        add("provenance labelled", "WARN", "no data_source column: provenance unrecorded")

    return pd.DataFrame(checks)


# --------------------------------------------------------------------------- #
# Spatial / temporal splitting
# --------------------------------------------------------------------------- #
def spatial_group_splits(groups: pd.Series, n_splits: int = 5) -> list[tuple[np.ndarray, np.ndarray]]:
    """Leave-group-out folds (e.g. leave-station-out or leave-state-out).

    Never puts the same location in both train and test: that is the leakage a
    random split creates and the reason station-level AUC overstates spatial skill.
    """
    from sklearn.model_selection import GroupKFold

    groups = np.asarray(groups)
    n_groups = len(pd.unique(groups))
    k = max(2, min(n_splits, n_groups))
    gkf = GroupKFold(n_splits=k)
    dummy = np.zeros(len(groups))
    return [(tr, te) for tr, te in gkf.split(dummy, groups=groups)]


def temporal_split(dates: pd.Series, cutoff_year: int) -> tuple[np.ndarray, np.ndarray]:
    """Train on years <= cutoff, test on years > cutoff. Returns positional indices."""
    d = pd.to_datetime(pd.Series(dates).reset_index(drop=True), errors="coerce")
    years = d.dt.year
    tr = np.where((years <= cutoff_year).to_numpy())[0]
    te = np.where((years > cutoff_year).to_numpy())[0]
    return tr, te


def describe_join_assumptions() -> str:
    """The assumptions a reviewer must accept before trusting a real merge."""
    return """
JOIN ASSUMPTIONS (state these in the report)
1. The forcing at the START of the window represents the state that the forecaster
   would have known at issue time. Averaging over the window would leak the outcome.
2. A 0.25 deg rainfall cell is treated as homogeneous. In hilly terrain this is a
   strong assumption: one cell can contain a valley and a ridge with different risk.
3. A GFD/DFO event is assumed to affect every cell inside its mapped extent, and
   no cell outside it. False negatives in the catalogue therefore become label noise.
4. Event metadata dates are day-resolution; the model's label therefore inherits up
   to +/- 12 h of temporal uncertainty on the peak.
5. Static terrain and land cover (2000/2020 epochs) are assumed constant across the
   whole study period.
6. Season-matched negatives are assumed to be true negatives. Where an unreported
   flood occurred, that row is mislabelled -- the dominant source of label noise.
"""

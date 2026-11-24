# Real-World Data Integration

This document answers one question: **how do you replace the simulated dataset with
genuine observations, without changing the model code and without fooling yourself?**

The machine-readable twin of this document is `src/floodrisk/real_data.py`
(`SOURCES`, `LABEL_SPEC`, `DatasetSpec`, `validate_labeled_dataset`). Keep them in sync.

---

## 0. The honest starting point

The shipped dataset is simulated (`is_synthetic = 1`). No metric in this repository is
a real-world performance claim. What follows is the exact procedure to produce a real
labelled table; it has **not** been executed in this workspace because the sources are
multi-gigabyte and require free account registrations.

```bash
# the code is already schema-driven, so the switch is one argument:
python scripts/build_dataset.py --validate data/raw/flood_risk_real.csv
python scripts/build_dataset.py --from-real data/raw/flood_risk_real.csv
python scripts/run_training.py
python scripts/validate_generalization.py
```

---

## 1. The four primary sources

### 1.1 NASA GPM IMERG V07 — rainfall forcing

| | |
|---|---|
| Provider | NASA GSFC / JAXA (GES DISC, PPS) |
| Portal | https://gpm.nasa.gov/data/directory |
| Archive | https://disc.gsfc.nasa.gov/datasets?keywords=gpm%20imerg%2007 |
| Spatial resolution | **0.1° × 0.1° (~10 km)** |
| Temporal resolution | **30 minutes** |
| Coverage | global 90°N–90°S, **January 1998 – present** (V07) |
| Latency | **Early ~4 h · Late ~14 h · Final ~3.5 months** |
| Format | HDF5 / NetCDF4 granules; daily and monthly accumulations provided |
| Licence | NASA open-data policy: free, no redistribution restriction; cite product + ATBD |

**Download procedure**

```bash
pip install earthaccess
# free Earthdata account; earthaccess prompts once and caches the token
python - <<'PY'
import earthaccess
earthaccess.login()
files = earthaccess.search_data(short_name="GPM_3IMERGHH",
                                version="07",
                                temporal=("2018-08-01", "2018-08-31"),
                                bounding_box=(74.0, 8.0, 78.0, 12.0))  # Kerala
earthaccess.download(files, "data/raw/gpm")
PY
```

Then aggregate each half-hourly granule to the model's window, per 0.1° cell:

- `rainfall_intensity_mm_hr` = **max** half-hourly rate inside the window
- `cumulative_rainfall_mm` = **sum** over the window
- `prev_rainfall_history_mm` = **sum over the 7 days strictly before** the window

**Limitations that must appear in the report**

1. It is a satellite retrieval, not a gauge. Over steep orographic terrain it can
   under- or over-estimate; only the Final run is gauge-adjusted over land.
2. 10 km is much coarser than a flash-flood cell — a cloudburst can be averaged away.
3. Early/Late runs are revisable; a "live" result is not reproducible unless the exact
   granules are archived.
4. Version changes (V06 → V07) alter frozen-surface screening and calibration.

### 1.2 NASA SRTM — terrain (elevation, slope)

| | |
|---|---|
| Provider | NASA / USGS (flown 2000) |
| Portal | https://earthexplorer.usgs.gov/ · https://lpdaac.usgs.gov/products/srtmgl1v003/ |
| Spatial resolution | **1 arc-second (~30 m)**; 3 arc-second (~90 m) outside 60°N–56°S |
| Temporal resolution | **static** (single 2000 epoch) |
| Coverage | 56°S–60°N at 30 m |
| Licence | **Public domain** (NASA/USGS) |

**Download procedure** — EarthExplorer (free account) → dataset *SRTM 1 Arc-Second Global*
→ select tiles → bulk download; or Copernicus DEM GLO-30 via
https://dataspace.copernicus.eu (freely available, newer and void-filled).

**Deriving the features correctly**

```python
# slope MUST be computed in a projected CRS (metres), never in degrees
dem_m  = dem.to_crs("EPSG:32644")          # UTM 44N for Uttarakhand
dx, dy = dem_m.res[0], dem_m.res[1]        # metres per pixel
grad_y, grad_x = np.gradient(dem_m.read(1), dy, dx)
slope_deg = np.degrees(np.arctan(np.hypot(grad_x, grad_y)))
```

**Limitations**

- Single 2000 epoch: blind to land-cover change and channel incision since.
- Radar DEM: 5–10 m vertical error, worse under canopy and in radar shadow; slope over
  cliffs is biased high; Himalayan voids need filling (SRTM v4.1 or Copernicus GLO-30).
- Computing slope from a degree-based gradient is a silent, latitude-dependent bug.
- Static terrain modulates risk but cannot explain event-to-event variation.

### 1.3 ESA CCI Soil Moisture — antecedent wetness

| | |
|---|---|
| Provider | ESA CCI / Copernicus Climate Change Service |
| Portal | https://climate.esa.int/en/projects/soil-moisture/ |
| Archive | https://cds.climate.copernicus.eu/datasets/satellite-soil-moisture |
| Spatial resolution | **0.25° × 0.25° (~25 km)** |
| Temporal resolution | **daily** (also 10-daily, monthly) |
| Coverage | global, **Nov 1978 – present** (v09.2 extends to end-2024) |
| Format | NetCDF |
| Licence | Copernicus/ESA CCI — free and open, **attribution required** |

**Download procedure**

```bash
pip install cdsapi     # free CDS account, accept the dataset licence once
python - <<'PY'
import cdsapi
c = cdsapi.Client()
c.retrieve("satellite-soil-moisture", {
    "format": "zip", "variable": "volumetric_surface_soil_moisture",
    "type_of_sensor": "combined_passive_and_active",
    "year": ["2018"], "month": ["08"],
    "day": [f"{d:02d}" for d in range(1, 32)],
    "time_aggregation": "day_average",
    "bbox": [8, 74, 12, 78],
}, "data/raw/cci_sm_2018_08.zip")
PY
```

Convert volumetric (m³/m³) to percent: `soil_moisture_pct = value * 100`. Use the value
**at the window start**, never an average over the event.

**Limitations**

- Retrieval depth is the top ~2–5 cm, not the root zone that generates runoff — a proxy.
- Dense canopy, forest and steep relief degrade the microwave signal; Himalayan forest
  cells are the least reliable in the product.
- RFI, frozen soil and open water create gaps/outliers — mask them, don't impute as "dry".
- 25 km mixes ridge and valley: coarser than the catchment that floods.
- Sensor era changes mean the error variance is not constant across 1978–2024.

### 1.4 Global Flood Database v1 — labels

| | |
|---|---|
| Provider | Cloud to Street + Dartmouth Flood Observatory (Tellman et al., 2021) |
| Portal | https://global-flood-database.cloudtostreet.info/ |
| Archive | https://developers.google.com/earth-engine/datasets/catalog/GLOBAL_FLOOD_DB_MODIS_EVENTS_V1 |
| Spatial resolution | **250 m** (MODIS) |
| Temporal resolution | event-based, **2000–2018, 913 events** |
| Format | GeoTIFF flood maps + CSV metadata; Earth Engine `ImageCollection` |
| Licence | Open for research/non-commercial use; cite Cloud to Street/DFO + Tellman et al. (2021) |

**Download procedure**

```bash
# bulk GeoTIFF (public GCS bucket, no credentials beyond gsutil)
gsutil -m cp -r gs://gfd_v1_4 data/raw/gfd

# or via Earth Engine (free EE account)
python - <<'PY'
import ee; ee.Initialize()
col = ee.ImageCollection("GLOBAL_FLOOD_DB/MODIS_EVENTS/V1").filterDate("2018-08-01","2018-08-31")
print(col.first().getInfo()["properties"])
PY
```

**Label construction**

1. Read the event metadata: `(dfoid, lat, lon, start_date, end_date, country)`.
2. Keep events inside the study area and inside 2000–2018.
3. For each event, emit one row per lead window `W ∈ {1,3,6,12,24} h` ending at the
   recorded peak; `flood_within_window = 1`.
4. Negatives: the **same cells**, on season-matched quiet days (same calendar months, no
   event within ±3 days), ratio ≈ 5:1.
5. `GFD` is the flood *extent*; a cell is positive if it intersects the mapped extent for
   that event.

**Limitations — most important for this project**

- 250 m MODIS **misses small, short-lived flash floods**, which are exactly the target.
  Hilly catchments are systematically under-detected, so recall on small events will be
  optimistic and label noise high.
- Cloud cover during the peak truncates the mapped extent.
- Coverage stops in 2018; Kerala 2018 is marginal, 2019–2024 events are absent →
  supplement with DFO (https://floodobservatory.colorado.edu/) and EM-DAT (academic
  registration required).
- Event dates are day-resolution, but the model's window is hourly: the label inherits up
  to ±12 h of temporal uncertainty.

---

## 2. Supporting sources

| Variable | Product | Resolution | Licence | Key limitation |
|---|---|---|---|---|
| Daily rainfall (India) | IMD 0.25° gridded rainfall | 0.25°, daily, 1901– | Free w/ acknowledgement | Sparse gauges in high Himalaya; daily totals hide the burst |
| Rivers, drainage | HydroSHEDS HydroRIVERS | 15 arc-sec | Free, non-commercial clause | Derived from 2000 DEM; misses ephemeral gullies |
| Land cover | ESA WorldCover 10 m | 10 m, 2020/2021 | CC BY 4.0 | Single epoch; must be aggregated to the forcing cell |
| Temperature, humidity | ERA5-Land | 0.1°, hourly, 1950– | Copernicus (attribution) | Reanalysis smooths valley extremes; humidity needs derivation from dewpoint |

Details, download snippets and full limitation lists: `src/floodrisk/real_data.py`
(`SOURCES[...]`) — render it with `python -c "from floodrisk.real_data import sources_markdown; print(sources_markdown())"`.

---

## 3. Designed labelled dataset (the target table)

`LABEL_SPEC` / `DatasetSpec` in `real_data.py` define it formally. Summary:

| Aspect | Design |
|---|---|
| Unit of observation | `(grid cell, issue time, lead window)` |
| Study area | hilly districts of India (Uttarakhand, Himachal, Kerala, Meghalaya, Mizoram, West Bengal) |
| Period | 2001–2018 (limited by GFD; extend with DFO/EM-DAT) |
| Grid | 0.25° cells (rendering IMERG 0.1° up, or re-grid to 0.1° and accept coarser soil moisture) |
| Windows | 1, 3, 6, 12, 24 h |
| Balance | ~5 negatives per positive, season-matched |
| Positives | GFD extent ∩ DFO/EM-DAT events |
| Negatives | same cells, same months, no event within ±3 days |

**Column-level construction**

| Column | Source | Rule |
|---|---|---|
| `event_id` | generated | `GFD-<dfoid>-<window>` |
| `observation_date` | event metadata | **window start** = peak − W |
| `location_name` | cell id or station | `R{row}C{col}` for grid cells |
| `state` | admin boundary join | required for leave-state-out validation |
| `latitude`, `longitude` | cell centre | — |
| `elevation_m`, `slope_deg` | SRTM | cell statistics (mean slope, mean elevation) |
| `river_proximity_m` | HydroRIVERS | distance from cell centre to nearest line, projected CRS |
| `drainage_density_km_per_km2` | HydroRIVERS + basin | channel length / basin area |
| `rainfall_intensity_mm_hr` | IMERG | max over window |
| `cumulative_rainfall_mm` | IMERG or IMD | sum over window |
| `prev_rainfall_history_mm` | IMD/IMERG | sum of 7 days **before** window start |
| `soil_moisture_pct` | C3S | value at window start × 100 |
| `temperature_c`, `humidity_pct` | ERA5-Land | value at window start |
| `land_cover` | WorldCover | majority class in the cell |
| `prediction_window_hr` | design | 1/3/6/12/24 |
| `flood_within_window` | GFD/DFO | 1 if flood inside the window |
| `data_source` | literal | `"GFD+DFO+IMERG+C3S+SRTM+HydroSHEDS+WorldCover+ERA5L"` |

Validate before training:

```bash
python scripts/build_dataset.py --validate data/raw/flood_risk_real.csv
```

`validate_labeled_dataset()` returns a PASS/WARN/FAIL table: schema completeness, label
balance, duplicates, physical bounds, missingness, time span, spatial units, provenance
labelling, and whether the target has crept into the feature list.

---

## 4. Validation protocol (no random leakage)

Implemented in `src/floodrisk/validation.py`, executed by
`scripts/validate_generalization.py`, reported in `reports/VALIDATION_REPORT.md`.

| Scheme | Split | Question answered |
|---|---|---|
| `random` | stratified 80/20 | benchmark, **optimistic** |
| `station` | GroupKFold on `location_name` | does it transfer to a **new location**? |
| `state` | GroupKFold on `state` | does it transfer to a **new region**? |
| `temporal` | train ≤ cutoff year, test > cutoff | does it work **forward in time**? |

The gap `ROC-AUC(random) − ROC-AUC(station|state|temporal)` is the **optimism** a random
split hides. Quote the grouped/temporal numbers when someone asks about another district.
For a real dataset, also consider a **spatial block** split (buffer between train and test
cells) to remove the effect of neighbouring cells sharing rainfall.

---

## 5. What you may and may not claim

**After the simulated audit only (current state):**

> "We built and validated the full supervised pipeline on a physics-informed simulated
> dataset, labelled as synthetic throughout, and quantified how much a random split
> overstates performance relative to leave-station-out and temporal validation."

**Allowed:** the pipeline is correct, reproducible, leakage-controlled, explainable, and
the generalisation protocol is defined.

**Not allowed:** "our model predicts flash floods with 96 % AUC" — that is a simulated
number and would not survive a reviewer asking to see the real eval.

**After the merge + retrain:** you may report the grouped/temporal metrics on real data,
with the source-specific limitations above and the label-noise discussion, and only then
call it a flash-flood prediction result.

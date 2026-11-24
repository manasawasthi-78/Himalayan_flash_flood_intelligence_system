# Data Provenance

This document exists for one reason: **so that nobody mistakes simulated numbers for
real observations.** Read it before quoting any metric from this project.

---

## 1. What actually ships in this repository

| Artefact | What it contains | Real or simulated? |
|---|---|---|
| `data/raw/flood_risk_raw.csv` | 16,968 rows, as delivered (deliberately dirty) | **SIMULATED** |
| `data/processed/flood_risk_clean.csv` | 16,800 rows after cleaning | **SIMULATED** |
| Every figure in `reports/figures/` | produced from the above | **SIMULATED** |
| `models/flood_risk_pipeline.joblib` | trained on the above | **SIMULATED** |
| `docs/PROVENANCE.md` (this file) | the real-data plan | — |

Every simulated row carries both stamps:

```text
is_synthetic = 1
data_source  = "PHYSICS-INFORMED SIMULATION"
```

The dashboard shows a red warning banner whenever `metrics.json` reports
`is_synthetic: true`.

## 2. Why is there a simulated dataset at all?

Because the honest alternative — a randomly generated table of numbers — would teach
nothing about hydrology, and because the real dataset cannot be downloaded inside a
single coding session: it is a manual, multi-source spatial join of several gigabytes
of NetCDF, GeoTIFF and binary grids.

The generator (`src/floodrisk/data_generation.py`) is **physics-informed**, not random:

```text
hazard = (0.06·cumulative + 0.75·intensity + 0.025·prev7day)
       × (0.35 + 0.65·saturation)          ← soil moisture
       × (0.55 + 0.50·runoff_coeff)        ← land cover
       × (0.65 + 0.55·terrain_factor)      ← slope + drainage density
       × (0.60 + 0.50·exp(-distance/1200)) ← river proximity
       × (0.80 + 0.50·log2(window)/log2(24))
       × site susceptibility,  + N(0, 0.35) unobserved drivers
```

then thresholded at the 82nd percentile (≈ 19 % positives) and perturbed with ~1.5 %
label flips to imitate reporting error. The correlations that emerge (intensity
ρ ≈ 0.59, cumulative ρ ≈ 0.57, 7-day history ρ ≈ 0.55, soil moisture ρ ≈ 0.43) are
the *intended* physical structure — which is precisely why a high score on this data
proves the pipeline works, and proves nothing about the real world.

It is a **test-bed for the method**, and it lets every downstream component
(cleaning, EDA, tuning, threshold policy, dashboard, report) be built and verified
end-to-end.

## 3. Why there is no single public "flash-flood dataset"

A supervised model needs one table with a row per (location, time, window) and a
binary label. No public dataset provides that for Indian hilly terrain, because:

* **Satellite and reanalysis products give features, not labels.** Rainfall, soil
  moisture, DEM and land cover are gridded *predictors*; none of them tells you
  whether a flood occurred.
* **Flood catalogues give labels, not features.** DFO, EM-DAT and the Global Flood
  Database record events (place, date, impact); they contain no soil moisture or slope.
* **Kaggle-style "flood prediction" CSVs** are usually either (a) a derived subset of
  the above, (b) a synthetic teaching set, or (c) a river-level time series for one
  gauge — none of which covers terrain features across hilly districts.
* **Resolution mismatch.** A 0.25° rainfall cell (~25 km) contains many catchments;
  a 250 m flood map contains many cells. The join must be done explicitly, and its
  assumptions must be stated.

So the dataset is **constructed** by a spatial-temporal join. That is normal practice
in the flood-ML literature, and it is what the recipe below does.

## 4. Genuine, free, citable sources

| # | Variable | Dataset | Provider / access | Resolution | Used for |
|---|---|---|---|---|---|
| 1 | Rainfall (daily) | IMD 0.25° gridded rainfall, 1901–present | [imdpune.gov.in](https://imdpune.gov.in/cmpg/Griddata/Rainfall_25_Bin.html) — yearly `.grd`, free with acknowledgement | 0.25°, daily, 135×129 | cumulative rain, 7-day history |
| 2 | Rainfall (sub-daily) | NASA GPM IMERG V07 (Final / Late) | [gpm.nasa.gov/data](https://gpm.nasa.gov/data) / GES DISC | 0.1°, 30 min | true rainfall **intensity** |
| 3 | Soil moisture | C3S / ESA CCI SM COMBINED | [CDS](https://cds.climate.copernicus.eu/datasets/satellite-soil-moisture) | 0.25°, daily, 1978– | antecedent soil moisture |
| 4 | Elevation & slope | SRTM 1-arcsec / Copernicus DEM GLO-30 | [earthexplorer.usgs.gov](https://earthexplorer.usgs.gov/) | 30 m | elevation, slope |
| 5 | Rivers, drainage density | HydroSHEDS HydroRIVERS | [hydrosheds.org](https://www.hydrosheds.org/products/hydrorivers) | 15 arc-sec vector | river proximity, drainage density |
| 6 | Land cover | ESA WorldCover 10 m | [esa-worldcover.org](https://esa-worldcover.org/en) | 10 m | land-cover class |
| 7 | Temperature, humidity | ERA5-Land | [CDS](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land) | 0.1°, hourly | temperature, humidity |
| 8 | Flood events (labels) | Global Flood Database v1 (913 events, 2000–2018) | [Earth Engine catalogue](https://developers.google.com/earth-engine/datasets/catalog/GLOBAL_FLOOD_DB_MODIS_EVENTS_V1), Cloud to Street / DFO | 250 m maps + metadata | positive labels |
| 9 | Flood catalogue | Dartmouth Flood Observatory; EM-DAT; GFID | [floodobservatory.colorado.edu](https://floodobservatory.colorado.edu/), CRED, USGS | event records | positive labels, dates |

**Licences.** IMD: free for research/education with acknowledgement. NASA/ESA/Copernicus:
open with attribution. HydroSHEDS: free with attribution, non-commercial clause.
EM-DAT: free for academic use after registration. Cite each source in the report —
the references section of `reports/PROJECT_REPORT.md` has the entries.

## 5. The merge, step by step

Full version: `data/reference/merge_recipe.txt` (generated by `scripts/build_dataset.py`).
Summary:

1. **Study area.** Hilly districts: Uttarakhand (Chamoli, Rudraprayag, Pithoragarh),
   Himachal (Kullu, Mandi, Shimla), Kerala (Idukki, Wayanad), Meghalaya (Cherrapunji).
2. **Positives.** For each DFO/GFD event, take its coordinates and peak date; build
   one row per lead-time window (1/3/6/12/24 h) ending at the peak.
3. **Negatives.** The same grid cells on **season-matched** non-event days (same
   months, no recorded event). Target ratio ≈ 4:1 to 6:1.
4. **Join rainfall.** IMD binary → `lat_index = round((lat-6.5)/0.25)`,
   `lon_index = round((lon-66.5)/0.25)`, or IMERG NetCDF by cell. Max intensity over
   the window; sum for cumulative; sum of the **7 days before** the window for history.
5. **Join soil moisture** at the window start (never averaged over the event itself).
6. **Join static terrain** once per cell: DEM elevation; slope from the projected-CRS
   gradient; distance to the nearest HydroRIVERS line; channel length / basin area.
7. **Join met + land cover** at the window start; map WorldCover codes to the six
   canonical classes.
8. **Validate** with `python scripts/build_dataset.py --validate <file.csv>`, then
   retrain.

### Leakage checklist (tick every box before believing a score)

- [ ] No feature uses data timestamped at or after the flood peak.
- [ ] The 7-day history window ends **before** the forecast window starts.
- [ ] Terrain is static and joined on a stable cell id.
- [ ] Negatives are season-matched, not random days from the whole year.
- [ ] For a transferability claim, split by catchment or by year, not by random row.

## 6. Switching to real data (no code changes)

```bash
python scripts/build_dataset.py --validate data/raw/flood_risk_real.csv
python scripts/build_dataset.py --from-real data/raw/flood_risk_real.csv
python scripts/run_training.py
streamlit run app/streamlit_app.py
```

Required schema (also in `data/reference/canonical_schema_template.csv`):

```text
event_id, observation_date, location_name, state, latitude, longitude,
elevation_m, rainfall_intensity_mm_hr, cumulative_rainfall_mm,
prev_rainfall_history_mm, soil_moisture_pct, slope_deg, river_proximity_m,
drainage_density_km_per_km2, temperature_c, humidity_pct, land_cover,
prediction_window_hr, flood_within_window, data_source
```

Optional columns (drainage density, 7-day history, …) may be omitted; the pipeline
imputes them, but say so in the report because it costs information.

## 7. How to describe this project honestly

Use this sentence, verbatim if needed:

> "We developed and validated the full supervised-learning pipeline on a
> physics-informed simulated dataset that is labelled as synthetic throughout, and
> documented the reproducible procedure for rebuilding the same table from public
> IMD, GPM, C3S, SRTM, HydroSHEDS, WorldCover and DFO/GFD data. Reported metrics
> quantify pipeline behaviour, not real-world forecast skill."

Do **not** write: "Our model predicts flash floods with 94 % AUC" without the
sentence above — that is the exact claim a reviewer will destroy in the viva.

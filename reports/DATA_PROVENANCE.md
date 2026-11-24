# Data provenance — real dataset pilot

Generated 2026-11-15 12:10 UTC.

Every row of `data/processed/flood_risk_real.csv` carries the source of each column in
`*_source` fields. This file states, per source, exactly what was fetched, from where, and
what was done to it.

## 1. Downloaded artefacts (hashed in this run)

| Key | Role | Bytes | Local path | SHA-256 (prefix) |
|---|---|---|---|---|
| `boundary` | state boundary | 23,017,977 | `data/raw/real/boundary/india_states.geojson` | `48769e32911313a4...` |
| `gfd_event` | flood extent labels | 26,140,903 | `data/raw/real/gfd/DFO_3164_From_20070812_to_20070817.zip` | `175d72f4bf7511e7...` |
| `hydrosheds` | river network | 90,510,995 | `data/raw/real/hydrosheds/HydroRIVERS_v10_as_shp.zip` | `29780b0a75f90024...` |

Machine-readable record with full hashes and timestamps:
`data/processed/flood_risk_real_meta.json`.

## 2. Per-column derivation

| Column | Source | Operation |
|---|---|---|
| `latitude`, `longitude` | grid definition | cell centre; cell = 0.1 deg, kept if centre is inside the HP polygon |
| `timestamp` | derived | 00:00 UTC on `observation_date`; features summarise the preceding 24 h |
| `rainfall_intensity` | ERA5-Land hourly `precipitation` | max hourly value in the 24 h antecedent window (mm/h) |
| `cumulative_rainfall` | same | sum over the same 24 h (mm) |
| `soil_moisture` | ERA5-Land `soil_moisture_0_to_7cm` | value at the window end (m3/m3) |
| `temperature` | ERA5-Land `temperature_2m` | mean over the window (degC) |
| `humidity` | ERA5-Land `relative_humidity_2m` | mean over the window (%) |
| `elevation` | AWS Terrain Tiles (terrarium PNG, z10) | mean of ~169 samples across the cell (m) |
| `slope` | same DEM | mean slope from finite differences on the sample lattice (deg) |
| `river_distance` | HydroSHEDS HydroRIVERS v10 Asia | shortest planar distance from cell centre to the nearest river segment (km) |
| `drainage_density` | same | channel length clipped to the cell / cell area (km/km2) |
| `flood_occurrence` | GFD v1.4 event 3164 band `flooded` | 1 if any non-permanent-water pixel in the cell is flooded **and** the date is inside the event window |
| `flood_occurrence_plausible`, `label_confidence` | derived | the same rule restricted to cells at or below 3500 m (explicit nival-zone screen, see the data-quality report) |
| `label_status` | derived | one of `flood_detected_in_gfd_extent`, `no_flood_detected_in_event_window`, `outside_event_window_no_catalogued_flood` |

Terrarium decoding: `elevation_m = (R*256 + G + B/256) - 32768`, the documented encoding of
the AWS Terrain Tiles product.

## 3. Licence and attribution

- **GFD v1.4 / event 3164**: Cloud to Street and the Dartmouth Flood Observatory;
  open for research with attribution; cite Tellman et al. (2021), *Nature* 596, 80-86.
- **ERA5-Land** (via the Open-Meteo archive API): ECMWF/Copernicus; free with attribution
  ("contains modified Copernicus Climate Change Service information").
- **AWS Terrain Tiles**: SRTM-derived, public domain (NASA/USGS); tile service by Mapzen/interline.
- **HydroSHEDS HydroRIVERS v10**: WWF/USGS; free with attribution, non-commercial terms.
- **State boundary**: geohacker/india, derived from 2011 Census administrative boundaries.

## 4. Honest gaps

- IMERG V07 could not be downloaded (Earthdata Login required; the GES DISC directory
  returns the NASA security banner, not a listing).
- ESA CCI soil moisture and the CDS ERA5-Land endpoints require a CDS API key that is not
  configured here; ERA5-Land values were therefore taken from the Open-Meteo archive API,
  which redistributes the same reanalysis fields.
- No value in the file is synthetic, interpolated across a missing product, or borrowed
  from the simulated development dataset.

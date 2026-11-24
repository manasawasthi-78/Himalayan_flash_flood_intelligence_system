# Real-world dataset report — Phase 4 pilot

**Generated:** 2026-11-15 12:10 UTC
**Dataset:** `data/processed/flood_risk_real.csv`
**Pilot event:** Himachal Pradesh monsoon floods, August 2007 (GFD event 3164, DFO annual id 156, 2007-08-12 to 2007-08-17)

## What this file is

A **single-event pilot**. It exists to prove that the acquisition → alignment → labelling
chain runs on genuine public data, and to expose its failure modes. It is **not** a
training set for a production model, and no model was retrained from it.

## Headline counts (measured, not estimated)

| Quantity | Value |
|---|---|
| Rows | 8,448 |
| Grid cells in Himachal Pradesh | 528 |
| Rows labelled flood (1) | 834 |
| Distinct cells with a mapped flood | 139 of 528 |
| Rows labelled no-flood-detected (0) | 7,614 |
| Dates | 2007-08-07 to 2007-08-22 |
| Latitude range | 30.45 to 33.15 N |
| Longitude range | 75.65 to 78.95 E |
| Elevation range | 287 to 5748 m |
| Slope range | 0.4 to 27.5 deg |
| Distance to nearest HydroRIVERS channel | 0.00 to 3.96 km |
| Max 24 h rainfall in the file | 179.7 mm |
| Max hourly rainfall in the file | 20.0 mm/h |
| Soil moisture range | 0.015 to 0.693 m3/m3 |

Label composition:

```
{
  "outside_event_window_no_catalogued_flood": 5280,
  "no_flood_detected_in_event_window": 2334,
  "flood_detected_in_gfd_extent": 834
}
```

## Label plausibility — read this before using the file

The raw GFD extent is **not** physically plausible as rainfall flooding over most of the
state. Splitting the event-window rows by elevation:

| Elevation band (m) | Event-window rows | Flood rows | Mean 24 h rainfall (mm) |
|---|---|---|---|
| (0, 1000] | 588 | 114 | 19.2 |
| (1000, 2000] | 540 | 6 | 26.4 |
| (2000, 3000] | 414 | 0 | 26.9 |
| (3000, 3500] | 174 | 0 | 13.8 |
| (3500, 4000] | 246 | 54 | 10.3 |
| (4000, 5000] | 780 | 354 | 6.5 |
| (5000, 6000] | 426 | 306 | 4.2 |

Only 120 of 834 positive rows (14%) lie at or below
3500 m. The rest sit at 4,000-6,000 m in Lahaul-Spiti and upper Kinnaur, where the same rows
carry 5-6 mm of modelled rainfall — an amount that cannot inundate a valley. That water is
almost certainly **snow, ice, or glacial melt-water misclassified by MODIS**, not flooding.

Two label columns are therefore shipped, and the difference is deliberate:

- `flood_occurrence` — the raw GFD rule (any non-permanent-water flooded pixel inside the
  event window). Unfiltered, as published.
- `flood_occurrence_plausible` — the same rule restricted to cells at or below 3500 m.
  120 rows, 20 distinct cells. This is the column a
  rainfall-driven model should use, and even it is a lower bound: the populated middle
  Himalaya (1,000-3,500 m) shows almost no detection at all because of MODIS under-detection
  and cloud cover during the event.

No model should be trained on either column until the high-altitude screen is independently
confirmed, which is exactly why this phase stopped at the dataset.

## Geographic coverage

528 cells of 0.1 deg (about 11 km) whose centre falls inside the Himachal
Pradesh state boundary from the geohacker/india state file. Coverage is the whole state,
not only the flooded districts, which is deliberate: non-detection elsewhere in the state
is what makes the positives meaningful.

Documented flood-affected units named in the DFO record for this event: **Mandi, Bilaspur,
Kinnaur, Hamirpur**, with the Beas and Sutlej systems named as the affected rivers.

## Temporal coverage

2007-08-07 to 2007-08-22 — 16 daily
issue times, each with a 24 h antecedent window ending 00:00 UTC. The GFD flood extent is a
3-day MODIS composite over 2007-08-12..2007-08-17, so a positive row means
"this cell was inside the mapped extent and the issue time fell in the event window",
**not** "it was under water at that hour".

## Downloaded sources (verified)

| Key | Role | Bytes | Path | SHA-256 (prefix) |
|---|---|---|---|---|
| `boundary` | state boundary | 23,017,977 | `data/raw/real/boundary/india_states.geojson` | `48769e32911313a4...` |
| `gfd_event` | flood extent labels | 26,140,903 | `data/raw/real/gfd/DFO_3164_From_20070812_to_20070817.zip` | `175d72f4bf7511e7...` |
| `hydrosheds` | river network | 90,510,995 | `data/raw/real/hydrosheds/HydroRIVERS_v10_as_shp.zip` | `29780b0a75f90024...` |

## Download failures (recorded, not worked around)

| Key | Product | Endpoint | Observed | Reason | Consequence |
|---|---|---|---|---|---|
| `gpm_imerg` | NASA GPM IMERG V07 (GES DISC) | `https://gpm1.gesdisc.eosdis.nasa.gov/data/GPM_L3/GPM_3IMERGDF.07/2007/08/` | HTTP 200 but body is the 'NASA IT Security Warning Banner' HTML page | GES DISC requires Earthdata Login; no credentials are configured on this machine | rainfall_intensity/cumulative_rainfall use ERA5-Land precipitation instead; IMERG-derived sub-daily intensity is absent |
| `esa_cci_sm` | ESA CCI Soil Moisture (CDS) | `https://cds.climate.copernicus.eu/api/v2` | HTTP 404 without an API key | CDS API requires a registered account and personal API key | soil_moisture comes from ERA5-Land (model) not CCI SM (satellite retrieval) |
| `era5_land_cds` | ERA5-Land via the Copernicus CDS API | `https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land` | not attempted: no CDS API key | same credential requirement as CCI SM | ERA5-Land variables were obtained from the Open-Meteo archive API instead, which serves the same ERA5-Land fields without a key |

## What is still missing before any real-world performance claim

1. **Sub-daily rainfall intensity from IMERG** — blocked by Earthdata Login. ERA5-Land is a
   0.1 deg model field; it cannot resolve a cloudburst over a 10 km cell.
2. **Satellite soil moisture (CCI)** — blocked by the CDS key. ERA5-Land soil moisture is a
   model state, so soil moisture and rainfall are not independent predictors here.
3. **More than one event.** A single event cannot support a temporal split, so no
   generalisation claim of any kind is possible yet.
4. **Independent flood labels.** GFD is the only label source; a second catalogue (DFO
   archive, EM-DAT, state SDMA reports) is needed to estimate label noise.

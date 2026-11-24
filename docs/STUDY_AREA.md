# Study area — Himachal Pradesh (Phase 4)

Defined for the real-data integration phase. Every number below was measured from the
artefacts written in this phase (`data/processed/flood_risk_real.csv`,
`data/processed/flood_risk_real_meta.json`), not estimated.

## 1. Boundary

| Item | Value |
|---|---|
| Administrative unit | State of Himachal Pradesh, India |
| Source | `data/raw/real/boundary/india_states.geojson` (geohacker/india, 2011 Census administrative boundaries) |
| Extracted subset | `data/raw/real/boundary/himachal_pradesh.geojson` |
| Bounding box used for the grid | 75.30-79.20 E, 29.80-33.40 N |
| Latitude extent of retained cells | 30.45-33.15 N |
| Longitude extent of retained cells | 75.65-78.95 E |

The boundary polygon is used as a **mask**, not as an area measurement: a cell is kept only
if its centre falls inside the polygon (point-in-polygon on the exterior and interior rings).

## 2. Analysis grid

| Item | Value |
|---|---|
| Cell size | 0.10 deg (~11 km), the native resolution of ERA5-Land and of IMERG |
| Retained cells | 528 (centres inside the state) |
| Mean cell area | ~104.5 km2 at the state's latitudes |
| Implied state coverage | ~55,000 km2, consistent with Himachal's official ~55,673 km2 |
| Elevation from the DEM (SRTM-derived, AWS Terrain Tiles z10) | 287 m to 5,748 m |

Cell counts by elevation band (one row per cell):

| Band (m) | Cells |
|---|---|
| 0-1,000 | 98 |
| 1,000-2,000 | 90 |
| 2,000-3,000 | 69 |
| 3,000-4,000 | 70 |
| 4,000-5,000 | 130 |
| 5,000-6,000 | 71 |

The elevation distribution matters: a third of the state's grid sits above 4,000 m in the
trans-Himalaya (Lahaul-Spiti), which is where the MODIS flood product produces most of its
false positives for this event (see `reports/DATA_QUALITY_REPORT.md`).

## 3. Flood-affected river basins

Basins were selected from the districts and rivers named in the DFO record for the pilot
event, intersected with the HydroSHEDS HydroRIVERS network downloaded in this phase.

| Basin (corridor) | Approximate box | Cells | Measured elevation | Mean slope | Mapped flood cells (raw / plausible) |
|---|---|---|---|---|---|
| Beas (Kullu-Mandi) | 76.90-77.45 E, 31.40-32.15 N | 48 | 981-4,613 m (mean 2,418) | 16.8 deg | 1 / 0 |
| Sutlej (Shimla-Kinnaur) | 77.10-78.60 E, 30.90-31.90 N | 124 | 1,211-5,116 m (mean 3,088) | 17.9 deg | 15 / 0 |
| Ravi / Chenab (Chamba) | 75.90-76.80 E, 32.20-33.10 N | 75 | 592-4,977 m (mean 2,963) | 19.4 deg | 14 / 1 |
| Lower Beas (Kangra-Hamirpur-Una) | 75.90-76.80 E, 31.50-32.20 N | 59 | 415-3,210 m (mean 830) | 4.5 deg | 10 / 10 |

The boxes are **documented approximations of each river corridor**, not basin polygons: no
HydroBASINS polygon layer was downloaded in this phase. They are used for reporting, not as
model features.

## 4. Selection methodology (in order)

1. **Boundary first.** The state polygon was taken from a public administrative-boundary
   file, so the study area is reproducible and not hand-drawn.
2. **Grid second.** A 0.10 deg grid was chosen because it is the native resolution of the two
   rainfall products the project targets (IMERG 0.1 deg) and of ERA5-Land (0.1 deg). A finer
   grid would imply resolution the forcing does not have; a coarser one would average a
   Himalayan valley with its ridge.
3. **Event third, and only from a real catalogue.** The Dartmouth Flood Observatory master
   list was downloaded and filtered to India, 2000-2018, centroid inside the Himachal window.
   That returned exactly two events: DFO 111 (Kashmir, 2010, centroid 33.53 N — outside the
   state) and **DFO 156 (Himachal Pradesh, 12-17 August 2007, centroid 31.24 N 76.53 E,
   "Mandi, Bilaspur, Kinnaur and Hamirpur", monsoonal rain, 76 dead, 15,000 displaced)**.
   DFO 156 maps to GFD v1.4 event **3164**, whose archive is
   `DFO_3164_From_20070812_to_20070817.zip` in the public `gfd_v1_4` bucket.
4. **One event only.** Per the phase instruction, the pilot stops at this single documented
   event. Expansion waits until the acquisition chain is validated — and the label-plausibility
   finding in the data-quality report is precisely the reason not to expand yet.

## 5. Why this pilot and not a bigger study area

- The GFD catalogue ends in 2018, so any event after that needs a different label source.
- Only events large enough for MODIS to map are in the catalogue, which biases the sample
  toward valley and plain inundation rather than the steep-catchment flash floods the project
  targets. Measured evidence for that bias is in `reports/DATA_QUALITY_REPORT.md` §2.
- A single event cannot support a temporal split, so no generalisation claim is possible from
  this dataset. The split configurations in `data/processed/flood_risk_real_splits.json` are
  prepared and deliberately unused.

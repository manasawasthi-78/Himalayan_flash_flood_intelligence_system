# Data quality report — real dataset pilot

Generated 2026-11-15 12:10 UTC from
`data/processed/flood_risk_real.csv` (8,448 rows, 528 cells).

## 1. Missing values (measured)

| Column | Missing fraction |
|---|---|
| `rainfall_intensity` | 0.00% |
| `cumulative_rainfall` | 0.00% |
| `soil_moisture` | 0.00% |
| `slope` | 0.00% |
| `elevation` | 0.00% |
| `river_distance` | 0.00% |
| `drainage_density` | 0.00% |
| `temperature` | 0.00% |
| `humidity` | 0.00% |
| `flood_occurrence` | 0.00% |

## 2. Label plausibility: high-altitude water detection (the dominant label defect)

| Elevation band (m) | Event-window rows | Flood rows | Mean 24 h rainfall (mm) |
|---|---|---|---|
| (0, 1000] | 588 | 114 | 19.2 |
| (1000, 2000] | 540 | 6 | 26.4 |
| (2000, 3000] | 414 | 0 | 26.9 |
| (3000, 3500] | 174 | 0 | 13.8 |
| (3500, 4000] | 246 | 54 | 10.3 |
| (4000, 5000] | 780 | 354 | 6.5 |
| (5000, 6000] | 426 | 306 | 4.2 |

85%+ of the positive rows are above 3,500 m with single-digit modelled rainfall. The pattern
is inconsistent with rain-generated flooding and consistent with MODIS water detection over
snow, ice and pro-glacial water. Consequences:

- The raw `flood_occurrence` column over this event is unusable as a rainfall-flood target.
- `flood_occurrence_plausible` (elevation <= 3500 m) keeps only 120 rows, which is
also the more useful number for any future modelling.
- Even the screened column contains almost nothing from 1,000-3,500 m, the populated and
actually flash-flood-prone belt. The 250 m MODIS composite simply does not see a
short-lived hill flood under monsoon cloud.

## 3. Resolution mismatch (the second quality issue)

| Quantity | Native resolution | Presented at | Effect |
|---|---|---|---|
| Flood label (GFD/MODIS) | 250 m | 0.1 deg cell | A positive means *some* pixel in an ~11 km cell was water; the fraction is kept per row so the threshold can be revisited. |
| Rainfall, soil moisture, T, RH (ERA5-Land) | 0.1 deg | 0.1 deg | Correct scale, but a model field: orographic extremes are smoothed. |
| Elevation (SRTM-derived terrarium) | ~30 m source, ~130 m at z10 | mean/slope over the cell | Slope is a cell average, so a single steep gully is invisible. `slope_max` is retained for this reason. |
| Rivers (HydroRIVERS) | ~500 m vector | nearest-line distance per cell | Channels below the 500 m source resolution - the gullies that cause flash floods - are absent. |

## 4. Sampling and bias

- **Detection bias.** MODIS at 250 m under-detects small, short-lived, cloud-covered
  mountain floods. The 139 cells flagged positive are a lower bound on the
  true flooded area; the label is biased toward large, low-gradient inundation.
- **Cloud bias.** The event composite required clear views; `gfd_pixels_valid` records how
  much of each cell had a usable observation, so cells with poor coverage are identifiable.
- **Permanent water excluded.** `gfd_pixels_flooded_new` removes pixels already mapped as
  permanent water by JRC, so river channels are not counted as flood.
- **Static terrain.** Elevation and rivers are single-epoch; they cannot explain
  event-to-event variation, only modulate susceptibility.

## 5. Antecedent-window integrity (leakage check)

Every feature is computed from data **strictly before** the row timestamp
(`met_hours_in_window` is between 20 and 24 by construction). The label is derived only
from the GFD composite. No feature is computed from the event window itself, so a model
cannot read the answer out of a feature - the risk here is reverse: with one event, a model
can learn "high antecedent rain in August 2007 in Himachal" as a shortcut for the event
itself. That is why no model was trained.

## 6. What would raise quality next

1. Add CCI soil moisture so soil state is observed independently of the rainfall that
   drives it (currently both come from the same reanalysis).
2. Add IMERG half-hourly intensity, which is the variable that actually discriminates a
   cloudburst from a wet day.
3. Add a second and third event year, with season-matched quiet days, to support a real
   temporal split.
4. Replace the 0.1 deg cell with a hillslope-scale unit (or a HydroSHEDS sub-basin) where
   the flood label is aggregated from 250 m pixels.

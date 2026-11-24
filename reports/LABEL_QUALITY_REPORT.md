# Label quality report — Phase 4.5

Generated 2026-11-15 12:50 UTC from `data/processed/multi_event_dataset.csv`.

## 1. Label columns and what each one means

| Column | Definition | What it does NOT mean |
|---|---|---|
| `raw_flood_label` | 1 if >=1 MODIS pixel in the cell is classed `flooded` **and** the row date falls inside the catalogue event window | not a confirmation of flooding at that hour |
| `verified_flood_label` | `raw_flood_label` = 1 **and** cell elevation <= 3500 m **and** cell clear views >= 60% **and** >= 2 flooded pixels | still a satellite detection, not a ground observation |
| `label_confidence` | `verified` / `raw_only` / `no_detection` / `outside_event_window` | not a probability |
| `snow_ice_flag` | 1 if cell mean elevation > 3500 m (nival-zone proxy) | not a snow-cover product |
| `cloud_contamination_flag` | 1 if the cell's median `clear_perc` < 60% | not per-pixel cloud masking |

The screens exist because Phase 4 showed that the raw MODIS extent over Himachal is
dominated by high-altitude water. They are applied to **remove** implausible positives, never
to convert a positive into a confirmed negative.

## 2. How many raw positives survive each screen

| event_id | raw positive rows | rejected: snow/ice (elev > 3500 m) | rejected: cloud (<60% clear) | rejected: <2 flooded pixels | kept: verified |
|---|---|---|---|---|---|
| HP_2007_08_DFO156 | 834 | 714 | 0 | 0 | 120 |
| HP_2005_07_DFO2689 | 6109 | 5207 | 0 | 41 | 861 |

The columns are cumulative in order: snow/ice is applied first, then cloud, then the pixel
count. `kept: verified` is what remains.

## 3. Elevation structure of the labels, per event

| event_id | elevation band (m) | rows | raw + | verified + | mean rain (mm) |
|---|---|---|---|---|---|
| HP_2007_08_DFO156 | (0, 1000] | 588 | 114 | 114 | 19.2 |
| HP_2007_08_DFO156 | (1000, 2000] | 540 | 6 | 6 | 26.4 |
| HP_2007_08_DFO156 | (2000, 3000] | 414 | 0 | 0 | 26.9 |
| HP_2007_08_DFO156 | (3000, 3500] | 174 | 0 | 0 | 13.7 |
| HP_2007_08_DFO156 | (3500, 4000] | 246 | 54 | 0 | 10.3 |
| HP_2007_08_DFO156 | (4000, 5000] | 780 | 354 | 0 | 6.5 |
| HP_2007_08_DFO156 | (5000, 6000] | 426 | 306 | 0 | 4.2 |
| HP_2005_07_DFO2689 | (0, 1000] | 4018 | 820 | 820 | 8.3 |
| HP_2005_07_DFO2689 | (1000, 2000] | 3690 | 41 | 41 | 10.7 |
| HP_2005_07_DFO2689 | (2000, 3000] | 2829 | 0 | 0 | 10.4 |
| HP_2005_07_DFO2689 | (3000, 3500] | 1189 | 41 | 0 | 7.9 |
| HP_2005_07_DFO2689 | (3500, 4000] | 1681 | 410 | 0 | 6.6 |
| HP_2005_07_DFO2689 | (4000, 5000] | 5330 | 2624 | 0 | 4.1 |
| HP_2005_07_DFO2689 | (5000, 6000] | 2911 | 2173 | 0 | 2.4 |

## 4. Does the verified label carry a physical signal?

| event_id | verified rows | rain (verified) mm | rain (no-detection) mm | elev (verified) m | river dist (verified) km |
|---|---|---|---|---|---|
| HP_2007_08_DFO156 | 120 | 19.30 | 18.30 | 596.00 | 0.63 |
| HP_2005_07_DFO2689 | 861 | 8.10 | 8.10 | 593.00 | 0.66 |

Read this carefully. A verified positive with *less* antecedent rainfall than a
no-detection row is not a contradiction on its own — the rows sit in different relief zones,
and ERA5-Land smooths orographic rainfall — but a large inversion would mean the label is
still tracking something other than rainfall-driven flooding.

## 5. Contamination that remains

1. **Snow and ice.** The nival screen is an elevation threshold, not a snow-cover mask. In a
   late-monsoon window, seasonal snow above 3500 m is likely, and MODIS water
   detection over wet snow remains a false-positive source. A real snow product (MOD10A1) or
   a NDSI band would be the correct fix.
2. **Cloud.** `clear_perc` is an event-level percentage, so a cell can pass the screen while
   the specific flood days were cloudy. It bounds the problem, it does not eliminate it.
3. **Scale.** A 250 m MODIS composite cannot see a short-lived flash flood in a steep
   catchment; the label favours wide, slow inundation in valleys and plains. Both events
   inherit this bias.
4. **Temporal resolution.** The 2007 event is a 6-day composite, the 2005 event a 41-day one.
   Daily rows inside the window therefore overstate temporal precision.

## 6. Rule applied to absence

A row with `raw_flood_label = 0` inside the event window is stored as
`no_flood_detected_in_event_window`. It is never described as a confirmed dry observation,
and any future model must be told that these are "no detection", not "no flood".

# Sentinel-1 flood detection report — Himachal Pradesh, July and August 2023

Generated 2026-11-23 19:32 UTC by `scripts/audit_phase46.py`.

## 1. Method (thresholds fixed before results)

| Step | Rule |
|---|---|
| Mosaic | all RTC granules intersecting the state bbox inside the event window |
| Reference | latest earlier pass per relative orbit (100, 129, 136, 56, 63) |
| Water | block mean VV <= -17.0 dB |
| Change | reference block > -17.0 dB and drop >= 3.0 dB |
| New water | water on event pass AND not water on reference AND change confirmed |
| Masks | slope <= 10 deg, elevation <= 3500 m, both passes valid |
| Aggregation | new-water blocks / valid blocks per 0.1 deg cell |
| Label floor | new-water fraction >= 0.02 |

## 2. Detection summary

| Event | Cells | >=1 block | >=5 blocks | >=10 blocks | >=25 blocks | >=0.5% | >=1% | >=2% | >=5% |
|---|---|---|---|---|---|---|---|---|---|
| HP_2023_07_SAR | 36 | 21 | 16 | 12 | 21 | 18 | 9 | 5 |
| HP_2023_08_SAR | 47 | 26 | 19 | 16 | 31 | 29 | 19 | 2 |

Confidence classes (rule in `classify_cell`):

| Event | Confirmed | Probable | Uncertain | Rejected |
|---|---|---|---|---|
| HP_2023_07_SAR | 1 | 7 | 22 | 498 |
| HP_2023_08_SAR | 0 | 10 | 25 | 493 |

## 3. Temporal correction

SAR labels are written only inside the verified event window; every row outside it is
`-1` (unobserved for labelling purposes) even though its meteorological columns are real.

| Event | Window | Days | Positive cells | Positive rows | Rows outside window |
|---|---|---|---|---|---|
| HP_2023_07_SAR | 2023-07-08..2023-07-13 | 6 | 8 | 48 | 4752 |
| HP_2023_08_SAR | 2023-08-11..2023-08-17 | 7 | 10 | 70 | 4224 |

Positive rows equal positive cells x window days in both events, so the label is a
cell-level composite applied to the acquisition window, not a daily re-detection.
Duplicate (event, cell, date) keys: 0.

## 4. Elevation screen

- A block is masked above 3500 m. A cell additionally needs a mean
  elevation at or below 3500 m, so a few low valley blocks inside a
  4,000 m cell cannot qualify the cell.
- Minimum block floors: Probable >= 5, Confirmed >= 10.
- Raw detections are preserved: 5 nival cells keep their block counts as
  Rejected rows rather than being deleted.
- Effect: all 18 labelled cells sit between 425 and
  790 m, in the Kangra / Una / Bilaspur valleys.

## 5. Labelled cells (Confirmed and Probable)

| Event | Cell | Lat, Lon | Elev (m) | River (km) | New-water blocks | Fraction | Window rain (mm) | Nearest IMD town | Class |
|---|---|---|---|---|---|---|---|---|---|
| HP_2023_07_SAR | `HP_32.00N_76.00E` | 32.05, 76.05 | 425 | 0.30 | 304 | 0.1224 | 96 | Kangra (21 km) | Confirmed |
| HP_2023_07_SAR | `HP_31.90N_76.10E` | 31.95, 76.15 | 461 | 0.20 | 180 | 0.0741 | 82 | Kangra (20 km) | Probable |
| HP_2023_07_SAR | `HP_32.00N_75.90E` | 32.05, 75.95 | 450 | 0.61 | 164 | 0.0656 | 152 | Kangra (31 km) | Probable |
| HP_2023_07_SAR | `HP_31.40N_76.40E` | 31.45, 76.45 | 565 | 0.30 | 98 | 0.0557 | 88 | Una (17 km) | Probable |
| HP_2023_07_SAR | `HP_31.30N_76.70E` | 31.35, 76.75 | 703 | 0.00 | 82 | 0.0553 | 90 | Bilaspur (2 km) | Probable |
| HP_2023_07_SAR | `HP_31.20N_76.60E` | 31.25, 76.65 | 634 | 0.30 | 56 | 0.0461 | 137 | Bilaspur (13 km) | Probable |
| HP_2023_07_SAR | `HP_31.80N_76.10E` | 31.85, 76.15 | 693 | 0.90 | 105 | 0.0444 | 79 | Kangra (30 km) | Probable |
| HP_2023_07_SAR | `HP_31.30N_76.60E` | 31.35, 76.65 | 624 | 0.99 | 53 | 0.0280 | 87 | Bilaspur (10 km) | Probable |
| HP_2023_08_SAR | `HP_32.00N_75.90E` | 32.05, 75.95 | 450 | 0.61 | 155 | 0.0620 | 41 | Kangra (31 km) | Probable |
| HP_2023_08_SAR | `HP_32.00N_76.00E` | 32.05, 76.05 | 425 | 0.30 | 140 | 0.0564 | 47 | Kangra (21 km) | Probable |
| HP_2023_08_SAR | `HP_31.40N_76.40E` | 31.45, 76.45 | 565 | 0.30 | 64 | 0.0364 | 44 | Una (17 km) | Probable |
| HP_2023_08_SAR | `HP_31.30N_76.60E` | 31.35, 76.65 | 624 | 0.99 | 65 | 0.0344 | 39 | Bilaspur (10 km) | Probable |
| HP_2023_08_SAR | `HP_31.20N_76.70E` | 31.25, 76.75 | 790 | 0.64 | 27 | 0.0317 | 36 | Bilaspur (9 km) | Probable |
| HP_2023_08_SAR | `HP_31.30N_76.50E` | 31.35, 76.55 | 611 | 0.60 | 40 | 0.0267 | 34 | Bilaspur (19 km) | Probable |
| HP_2023_08_SAR | `HP_31.30N_76.70E` | 31.35, 76.75 | 703 | 0.00 | 37 | 0.0249 | 34 | Bilaspur (2 km) | Probable |
| HP_2023_08_SAR | `HP_31.90N_76.10E` | 31.95, 76.15 | 461 | 0.20 | 56 | 0.0231 | 42 | Kangra (20 km) | Probable |
| HP_2023_08_SAR | `HP_31.20N_76.60E` | 31.25, 76.65 | 634 | 0.30 | 28 | 0.0230 | 41 | Bilaspur (13 km) | Probable |
| HP_2023_08_SAR | `HP_32.10N_76.00E` | 32.15, 76.05 | 539 | 1.20 | 51 | 0.0222 | 38 | Kangra (21 km) | Probable |

## 6. What the detector cannot see

- Channels narrower than one 200 m block (most first-order streams in the state).
- Slopes above 10 deg, which excludes the landslide-dominated
  upper catchments where much of the 2023 damage occurred.
- Areas above 3500 m and the ~65% of the grid outside the
  valid mask.
- Timing: one composite per event window, so a flood that peaked and receded between
  acquisitions is invisible.

The reported footprint is therefore a lower bound on inundation.

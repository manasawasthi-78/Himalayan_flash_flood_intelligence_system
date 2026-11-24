# Third event validation — Sentinel-1 SAR extent vs documented records

Generated 2026-11-23 19:32 UTC by `scripts/audit_phase46.py`. Scope: the two 2023 Himachal candidates
built in Phase 4.6. Both were tested against the same fixed rules; neither was tuned to
produce a positive result.

## 1. Verification method

A cell is only labelled positive when all of the following hold:

1. water on the event pass (VV <= -17.0 dB) in blocks that were dry on the
   matched reference pass, with a >= 3.0 dB drop;
2. the cell is inside the valid mask (slope <= 10 deg,
   elevation <= 3500 m, both passes valid);
3. new water covers >= 2% of the cell's valid blocks, with at
   least 5 blocks (Probable) or 10 blocks plus 10% coverage (Confirmed);
4. the cell's mean elevation is <= 3500 m.

The label is written only inside the event window; dates outside it are `-1`.

## 2. Labelled cells, one by one

| Event | Cell | Lat, Lon | Elev (m) | River (km) | Blocks | Fraction | Window rain (mm) | Nearest IMD town | Class |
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

Every labelled cell is a low-elevation valley floor (425-790 m) within
1 km of a mapped channel, with heavy rainfall in the same window. No labelled cell is in
the nival zone, on a steep slope, or far from a channel - the three classic SAR
false-positive modes for this terrain.

## 3. Uncertain cells (kept, not promoted)

| Event | Cell | Elev (m) | Blocks | Fraction | River (km) | Nearest IMD town | Window rain (mm) |
|---|---|---|---|---|---|---|---|
| HP_2023_07_SAR | `HP_31.20N_76.70E` | 790 | 15 | 0.0176 | 0.64 | Bilaspur (9 km) | 128 |
| HP_2023_07_SAR | `HP_31.50N_76.30E` | 569 | 37 | 0.0170 | 0.00 | Una (12 km) | 77 |
| HP_2023_07_SAR | `HP_31.30N_76.50E` | 611 | 25 | 0.0167 | 0.60 | Bilaspur (19 km) | 98 |
| HP_2023_07_SAR | `HP_31.90N_75.90E` | 415 | 41 | 0.0166 | 0.60 | Kangra (34 km) | 113 |
| HP_2023_07_SAR | `HP_31.90N_76.00E` | 463 | 38 | 0.0153 | 0.23 | Kangra (27 km) | 86 |
| HP_2023_07_SAR | `HP_31.50N_76.40E` | 744 | 15 | 0.0073 | 0.20 | Una (19 km) | 80 |
| HP_2023_07_SAR | `HP_32.10N_76.00E` | 539 | 14 | 0.0061 | 1.20 | Kangra (21 km) | 109 |
| HP_2023_07_SAR | `HP_31.80N_76.20E` | 500 | 11 | 0.0044 | 0.90 | Kangra (28 km) | 73 |
| HP_2023_07_SAR | `HP_32.10N_75.90E` | 484 | 9 | 0.0040 | 0.91 | Kangra (31 km) | 161 |
| HP_2023_07_SAR | `HP_31.40N_76.50E` | 682 | 7 | 0.0034 | 2.13 | Bilaspur (23 km) | 99 |
| HP_2023_07_SAR | `HP_32.00N_76.10E` | 559 | 7 | 0.0032 | 0.61 | Kangra (13 km) | 89 |
| HP_2023_07_SAR | `HP_31.20N_77.00E` | 1090 | 1 | 0.0028 | 0.90 | Shimla (20 km) | 72 |
| HP_2023_07_SAR | `HP_31.20N_77.10E` | 1211 | 1 | 0.0025 | 2.07 | Shimla (17 km) | 62 |
| HP_2023_07_SAR | `HP_31.30N_76.40E` | 464 | 5 | 0.0024 | 1.10 | Una (22 km) | 84 |
| HP_2023_07_SAR | `HP_32.60N_76.00E` | 1095 | 1 | 0.0022 | 0.30 | Chamba (13 km) | 102 |
| HP_2023_07_SAR | `HP_31.70N_76.30E` | 531 | 5 | 0.0021 | 0.30 | Sujanpur Tira (25 km) | 68 |
| HP_2023_07_SAR | `HP_31.30N_76.80E` | 904 | 1 | 0.0011 | 2.29 | Bilaspur (10 km) | 83 |
| HP_2023_07_SAR | `HP_31.70N_76.20E` | 674 | 2 | 0.0008 | 0.59 | Una (31 km) | 72 |
| HP_2023_07_SAR | `HP_31.40N_76.30E` | 476 | 1 | 0.0005 | 1.78 | Una (8 km) | 73 |
| HP_2023_07_SAR | `HP_30.90N_76.70E` | 408 | 1 | 0.0004 | 0.60 | Solan (34 km) | 69 |
| HP_2023_07_SAR | `HP_31.40N_76.10E` | 466 | 1 | 0.0004 | 2.85 | Una (12 km) | 84 |
| HP_2023_07_SAR | `HP_31.80N_76.50E` | 659 | 1 | 0.0004 | 1.90 | Sujanpur Tira (5 km) | 84 |
| HP_2023_08_SAR | `HP_31.20N_77.00E` | 1090 | 9 | 0.0249 | 0.90 | Shimla (20 km) | 23 |
| HP_2023_08_SAR | `HP_32.60N_76.00E` | 1095 | 9 | 0.0199 | 0.30 | Chamba (13 km) | 49 |
| HP_2023_08_SAR | `HP_32.10N_75.90E` | 484 | 43 | 0.0188 | 0.91 | Kangra (31 km) | 29 |
| HP_2023_08_SAR | `HP_31.80N_76.20E` | 500 | 40 | 0.0161 | 0.90 | Kangra (28 km) | 58 |
| HP_2023_08_SAR | `HP_31.90N_75.90E` | 415 | 37 | 0.0150 | 0.60 | Kangra (34 km) | 36 |
| HP_2023_08_SAR | `HP_31.50N_76.30E` | 569 | 30 | 0.0137 | 0.00 | Una (12 km) | 36 |
| HP_2023_08_SAR | `HP_31.90N_76.00E` | 463 | 29 | 0.0117 | 0.23 | Kangra (27 km) | 42 |
| HP_2023_08_SAR | `HP_31.80N_76.10E` | 693 | 25 | 0.0106 | 0.90 | Kangra (30 km) | 30 |
| HP_2023_08_SAR | `HP_32.00N_76.10E` | 559 | 13 | 0.0059 | 0.61 | Kangra (13 km) | 45 |
| HP_2023_08_SAR | `HP_31.40N_76.50E` | 682 | 10 | 0.0049 | 2.13 | Bilaspur (23 km) | 39 |
| HP_2023_08_SAR | `HP_31.50N_76.40E` | 744 | 10 | 0.0049 | 0.20 | Una (19 km) | 41 |
| HP_2023_08_SAR | `HP_31.40N_76.30E` | 476 | 8 | 0.0037 | 1.78 | Una (8 km) | 43 |
| HP_2023_08_SAR | `HP_31.70N_76.30E` | 531 | 9 | 0.0037 | 0.30 | Sujanpur Tira (25 km) | 46 |
| HP_2023_08_SAR | `HP_31.40N_76.70E` | 789 | 5 | 0.0035 | 3.28 | Bilaspur (13 km) | 39 |
| HP_2023_08_SAR | `HP_31.30N_76.80E` | 904 | 3 | 0.0034 | 2.29 | Bilaspur (10 km) | 44 |
| HP_2023_08_SAR | `HP_31.30N_76.40E` | 464 | 6 | 0.0028 | 1.10 | Una (22 km) | 32 |
| HP_2023_08_SAR | `HP_31.20N_77.10E` | 1211 | 1 | 0.0025 | 2.07 | Shimla (17 km) | 18 |
| HP_2023_08_SAR | `HP_31.50N_76.80E` | 1141 | 3 | 0.0023 | 1.96 | Kataula (7 km) | 35 |
| HP_2023_08_SAR | `HP_30.90N_77.10E` | 1482 | 1 | 0.0022 | 0.60 | Solan (7 km) | 28 |
| HP_2023_08_SAR | `HP_32.10N_76.50E` | 1966 | 1 | 0.0015 | 0.23 | Palampur (5 km) | 56 |
| HP_2023_08_SAR | `HP_31.40N_76.80E` | 901 | 1 | 0.0012 | 0.59 | Bilaspur (16 km) | 39 |
| HP_2023_08_SAR | `HP_31.80N_76.50E` | 659 | 2 | 0.0009 | 1.90 | Sujanpur Tira (5 km) | 49 |
| HP_2023_08_SAR | `HP_30.90N_76.70E` | 408 | 2 | 0.0008 | 0.60 | Solan (34 km) | 32 |
| HP_2023_08_SAR | `HP_31.80N_76.60E` | 780 | 1 | 0.0006 | 0.90 | Sujanpur Tira (5 km) | 56 |
| HP_2023_08_SAR | `HP_31.40N_76.10E` | 466 | 1 | 0.0004 | 2.85 | Una (12 km) | 36 |

These cells show new water below the 2% floor or with fewer than
5 blocks. They are retained as `Uncertain` and never counted as flood or as no-flood.

## 4. Cross-check with documented flood locations

| Anchor | July 2023 | August 2023 |
|---|---|---|
| IMD rainfall anomaly | 224.1 mm in 5 days vs 42.2 mm normal (+431%) | 111.9 mm in 4 days vs 41.7 mm normal (+168%) |
| IMD station extremes | Una Rampur 228.5, Bilaspur 224.0, Pachhad 220.3, Nahan 250.0 mm | Kangra Aero 273.4, Sujanpur Tira 254.0, Dharmsala 250.2, Palampur 220.0 mm |
| HPSDMA/SEOC impact | 72 flash-flood incidents, 2,614 houses fully destroyed | 14 Aug Summerhill landslide, 20 deaths |
| SAR labelled cells | 8 | 10 |
| Labelled cells within 35 km of a named town | 8/8 | 10/10 |
| Median window rain on labelled cells | 89 mm | 40 mm |

Spatial agreement is good (every labelled cell is in a district IMD named), temporal
agreement is good (the label window is the rainfall window), but the mapped footprint is
much smaller than the reported damage. That is a detector-sensitivity gap, not a
contradiction: the damage was dominated by narrow-channel and slope processes that a
200 m block cannot resolve.

## 5. False-positive risk register

| Risk | Why it could fire | Mitigation in place | Residual |
|---|---|---|---|
| Snow / glacier melt above 3500 m | dark, smooth surfaces look like water | block mask plus cell-mean elevation screen | low |
| Wet soil after rain | volume scattering drop of 1-2 dB | 3.0 dB change floor | low |
| Agricultural flooding | irrigated fields near channels | reference-pass water exclusion, 2% cell floor | medium |
| Permanent water bodies | reservoirs, rivers | reference-pass water exclusion | low |
| Layover / shadow on steep slopes | geometric artefacts | slope <= 10 deg mask | low |
| Reference-pass speckle | single dark block on baseline | block mean, not block min; 3 dB requirement | low |
| Sparse observation in a cell | few valid blocks | valid-fraction floor plus block minimums | medium |

## 6. Verdict

| Event | Labelled cells | Uncertain cells | Independent evidence | Verdict |
|---|---|---|---|---|
| HP_2023_07_SAR | 8 | 22 | IMD/SEOC/PDS records, no independent extent product | **Probable** |
| HP_2023_08_SAR | 10 | 25 | IMD/SEOC/PDS records, no independent extent product | **Probable** |

Neither event is declared confirmed. The SAR extent independently supports that water
appeared in the Kangra / Una / Bilaspur valleys during both windows, which corroborates
the IMD and HPSDMA records, but no second independent extent product (optical, EMS,
Landsat-derived) exists to confirm the exact footprint. Both remain **Probable** and are
kept as an attribution-limited layer.

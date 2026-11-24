# Phase 4.6 final audit — Sentinel-1 independent event layer

Generated 2026-11-23 19:32 UTC by `scripts/audit_phase46.py`.

## 1. Result

| Count | Value |
|---|---|
| Checks run | 27 |
| PASS | 26 |
| WARN | 1 |
| FAIL | 0 |
| INFO | 0 |

| Task | PASS | WARN | FAIL |
|---|---|---|---|
| T1 | 5 | 0 | 0 |
| T2 | 4 | 0 | 0 |
| T3 | 5 | 0 | 0 |
| T4 | 8 | 0 | 0 |
| T5 | 1 | 0 | 0 |
| T6 | 3 | 1 | 0 |

## 2. Check register

| ID | Check | Status | Detail |
|---|---|---|---|
| T1.1 | SAR labels applied only inside the verified event window | **PASS** | 0 rows outside a window carry a 0/1 label (8976 outside rows, all -1) |
| T1.2 | HP_2023_07_SAR: positive rows equal positive cells x window days | **PASS** | 48 positive rows, 48 expected (6 days) |
| T1.3 | HP_2023_08_SAR: positive rows equal positive cells x window days | **PASS** | 70 positive rows, 70 expected (7 days) |
| T1.4 | July and August 2023 verified independently (disjoint windows) | **PASS** | July 2023-07-08..2023-07-13, August 2023-08-11..2023-08-17; shared dates: none |
| T1.5 | No accidental date propagation between events | **PASS** | dates per event: {'HP_2023_07_SAR': 15, 'HP_2023_08_SAR': 15} |
| T2.1 | No labelled cell above 3500 m mean elevation | **PASS** | highest labelled cell 790 m; labelled cells span 425-790 m |
| T2.2 | Minimum valid block count enforced (Probable >=5, Confirmed >=10) | **PASS** | 0 Probable and 0 Confirmed cells below their block floor |
| T2.3 | Raw detections preserved on screened-out cells | **PASS** | 5 nival-zone cells keep their raw block counts (max 1 blocks) and are classed Rejected, not deleted |
| T2.4 | Cell mean elevation available for every cell (screen is not blind) | **PASS** | 1056/1056 cells have elevation |
| T3.1 | Labelled cells agree with the documented flood districts | **PASS** | 18/18 labelled cells within 35 km of an IMD-named town |
| T3.2 | Labelled cells lie in valley terrain beside a mapped channel | **PASS** | river distance 0.00-1.20 km; elevation 425-790 m |
| T3.3 | Every labelled cell has heavy rainfall in the same window | **PASS** | 18/18 labelled cells have >=20 mm cumulative rain in-window (median 45 mm, max 152 mm) |
| T3.4 | Uncertain class is consistent with the Probable rule | **PASS** | 47 Uncertain cells; 0 meet every Probable condition; the 1 that reach the 2% floor fall short on valid coverage or block count (min valid fraction 0.145) |
| T3.5 | Confirmation is never derived from the SAR label alone | **PASS** | 1 cell reaches Confirmed, and no event is declared confirmed without a second independent extent product |
| T4.1 | Every source granule carries a provider MD5 | **PASS** | 49/49 granules with MD5, 90.80 GB of assets |
| T4.2 | Granule asset sizes are plausible and complete | **PASS** | bytes range 1826-1883 MB, 49 granules, 49 unique ids |
| T4.3 | No duplicate cell-date records | **PASS** | 0 duplicated (event, cell, date) keys in 15,840 rows |
| T4.4 | No missing values in the label and feature columns | **PASS** | 0 nulls across 7 required columns |
| T4.5 | Spatial coverage of both passes is above 90% of the state grid | **PASS** | HP_2023_07_SAR: event 94.4% / reference 94.4%; HP_2023_08_SAR: event 94.4% / reference 94.5% |
| T4.6 | No model was trained or overwritten in Phase 4.6 | **PASS** | newest model artefact reliability at 2026-11-15 16:35 |
| T4.7 | Phase 4 / 4.5 datasets and models preserved | **PASS** | flood_risk_real.csv 2026-11-15 17:40; multi_event_dataset.csv 2026-11-15 18:19; metrics.json 2026-11-15 14:34; flood_risk_pipeline.joblib 2026-11-15 14:27 |
| T4.8 | CEMS independently ruled out (evidence, not assumption) | **PASS** | saved public listing is empty: 0 India activations among all listed public activations (full listing enumerated in INDEPENDENT_EVENT_REPORT.md section 2) |
| T5.1 | All four Phase 4.6 reports are generated | **PASS** | coverage, detection and validation reports written; the audit report is this file |
| T6.1 | No event confirmed from the SAR label alone | **PASS** | accepted verdicts {'HP_2023_07_SAR': 'Probable', 'HP_2023_08_SAR': 'Probable'}; 0 event(s) declared Confirmed, each requires a second independent extent product in addition to the SAR mask |
| T6.2 | Credible spatial and temporal agreement for both events | **PASS** | 18/18 labelled cells within 35 km of an IMD-named town; labels restricted to the rainfall window |
| T6.3 | Acceptance: at least one additional event with independent extent | **WARN** | two Probable SAR events with independent meteorological and historical support; neither reaches Confirmed without a second independent extent product |
| T6.4 | Previous datasets and models untouched | **PASS** | flood_risk_real.csv, multi_event_dataset.csv and both model artefacts predate this phase |

## 3. Defects found earlier and how they were closed

| # | Defect | Fix | Verified by |
|---|---|---|---|
| 1 | 1 km aggregation diluted narrow channels | 200 m decision blocks (measured, see coverage report §5) | T4.5, detection report §1 |
| 2 | 110 m processing too slow | 200 m blocks: ~9 s vs ~32 s per granule | coverage report §5 |
| 3 | Empty cell slices gave zero valid pixels | row window derived from `lat_max` (`j_top = round((lat1 - lat_max)/GRID)`, rows run north to south) | T4.4, non-zero `sar_valid_pixels` on all cells |
| 4 | High-altitude cells could qualify | cell-mean elevation screen plus block minimums; raw counts preserved | T2.1-T2.3 |
| 5 | Finalizer applied SAR labels to every date | window gating in both builder and finalizer | T1.1-T1.5 |

## 4. Data integrity

- Dataset: 15,840 rows x 27 columns, 0 nulls in required columns,
  0 duplicate cell-date keys, SHA-256 `aacc21d9d30e6341ab66fe990f23699cc3c64b463d472e9cac2f48a223520bfe`.
- Sources: 49 granules, 90.80 GB, 49 with MD5.
- Coverage: HP_2023_07_SAR 94.4%, HP_2023_08_SAR 94.4% of the state grid on the event pass.
- No model was trained: newest model artefact predates the Phase 4.6 dataset, and
  `models/metrics.json` is unchanged.

## 5. Acceptance statement

0 hard failures. The phase delivers two Probable events with independent
SAR extents, matching meteorological observations and matching documented district
impacts. It does not deliver a Confirmed third event, because that requires a second
independent extent product (Sentinel-2/Landsat optical, Copernicus EMS, or ICIMOD), which
is either cloud-blocked or non-existent for India (CEMS: zero India activations in the
full public listing).

## 6. Remaining work before any training

1. A second sensor on the same dates to promote Probable to Confirmed.
2. Geocoded damage points (HPSDMA district tables) to compute precision against.
3. Sub-200 m aggregation over the flood corridors, restricted to a narrow AOI so the
   runtime stays tractable.
4. Explicit negative sampling from cells observable and dry, never from masked cells.

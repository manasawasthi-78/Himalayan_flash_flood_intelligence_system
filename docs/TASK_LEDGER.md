# Task Ledger — Audit and Real-Data Readiness

Generated at the end of the audit. Status is measured, not remembered: every
**DONE** line has an artefact you can open or a command you can re-run.

---

## Completed

### Task 1 — Inspect the project
- **DONE** 39/39 expected files present (10 library modules, 10 scripts, 21 figures,
  notebook, 5 docs, 4 reports, data + models).
- **DONE** Structure preserved: no module was renamed, moved or rewritten. The audit added
  modules alongside the existing ones (`real_data.py`, `validation.py`) and one new
  script per deliverable.
- Evidence: `reports/audit.json` → `group: files`.

### Task 2 — Run every module, find missing dependencies and broken paths
- **DONE** 14/14 core dependencies import; all 15 library modules import cleanly.
- **FOUND AND FIXED** `nbformat`, `nbclient`, `ipykernel` were missing → installed, and
  added to `requirements.txt` as the notebook-execution extra.
- **FOUND** `tabulate` is absent, so `pandas.DataFrame.to_markdown()` raises. The project
  never depended on it (its own markdown writers are used); `scripts/validate_generalization.py`
  now carries a local renderer instead of adding a dependency. `tabulate` is listed as an
  optional extra in `requirements.txt`.
- **FIXED** `train.py` could not persist the losing models (only the winner was saved).
  It now dumps every candidate as it is trained.
- **FOUND** figure 16 (`16_feature_importance.png`) is never produced. Cause is structural,
  not a bug: the winner (SVM-RBF) has no `feature_importances_`, so the pipeline uses
  permutation importance (figure 17). Documented in the audit and in the report.
- Evidence: `reports/AUDIT_REPORT.md` groups `deps`, `files`.

### Task 3 — Verify the eight integrity claims

| Claim | Result | Evidence |
|---|---|---|
| 16,800 records | **PASS** — 16,800 rows | audit `data / row count` |
| No unintended missing values | **PASS** — 0 missing in ids/label; 2,165 cells (0.56 %) in six sensor columns by design, max 4.1 % per column, all imputed inside the pipeline on training folds | audit `data / missing*` |
| No data leakage | **PASS** — target excluded, max \|Spearman\| = 0.594, engineering never touches the label, disjoint train/test indices, deterministic fits | audit `leakage` |
| All seven models saved | **PASS** — 7 bundles in `models/candidates/`, all load and predict | `models/candidates/candidates_index.csv` |
| Metrics reproducible | **PASS** — recomputed from the saved bundle: max \|Δ\| = 0.00e+00; refitting all 7 from recorded params reproduces the recorded AUC exactly | audit `models / metrics reproduce` |
| Permutation importance contains only genuine features | **PASS** — 14/14 modelled features, zero id/date columns | `models/permutation_importance.csv` |
| SHAP works | **PASS** — `PermutationExplainer`, figure 18, 15 features | `models/feature_importance_shap.csv` |
| Notebook executes | **PASS** — all 27 code cells, 42 s, 0 error outputs, executed copy saved | `notebooks/01_flood_risk_experiments.ipynb` |

**One warning is real and is left visible:** the main experiment's random split shares all
14 stations and all 10 years between train and test. That is not a bug — it is the standard
benchmark — but it measures interpolation, not transfer. Task 6 exists to quantify it, and
`reports/AUDIT_REPORT.md` records the warning rather than hiding it.

### Task 4 — Real-world data integration
- **DONE** `src/floodrisk/real_data.py` — 8-product catalogue (GPM IMERG V07, SRTM GL1,
  ESA CCI Soil Moisture, Global Flood Database, plus IMD, HydroSHEDS, WorldCover, ERA5-Land)
  with provider, portal, resolution, latency, format, **download procedure**, **licence**
  and **limitations** for each; `sources_markdown()` renders it into a report.
- **DONE** `docs/REAL_DATA_SOURCES.md` — the same content as readable documentation,
  including runnable download snippets and the "what you may / may not claim" section.
- No data was downloaded and none was fabricated.

### Task 5 — Labelled-dataset design
- **DONE** `LABEL_SPEC` + `DatasetSpec` (unit of observation, study area, grid, windows,
  class balance, positive/negative sampling rules, leakage rules, required columns).
- **DONE** Column-by-column construction table (which source fills which column, and the
  exact aggregation) in `docs/REAL_DATA_SOURCES.md` §3.
- **DONE** `validate_labeled_dataset()` — a 9-check gate (schema, balance, duplicates,
  bounds, missingness, span, spatial units, provenance, label-in-features) runnable before
  training: `python scripts/build_dataset.py --validate <csv>`.
- **DONE** `describe_join_assumptions()` — the six assumptions a reviewer must accept.

### Task 6 — Geographic and temporal validation
- **DONE** `src/floodrisk/validation.py` — four schemes (`random`, leave-station-out,
  leave-state-out, train-past/test-future), GroupKFold-based, never sharing a station or a
  year between train and test.
- **DONE** `scripts/validate_generalization.py` → `models/validation_generalization*.csv`,
  figure 21, and `reports/VALIDATION_REPORT.md`.
- **MEASURED** optimism gap (AUC, mean over 3 models): station +0.002, state −0.001,
  temporal −0.002. Interpretation in the report: the simulator is *stationary*, so it
  cannot demonstrate the optimism a random split hides — the protocol is verified, the
  magnitude must come from real data. That negative result is reported, not massaged.

### Task 7 — Validation report
- **DONE** `reports/VALIDATION_REPORT.md` — both sides of the comparison table, with the
  real-world column explicitly marked **not measured**, and a placeholder that fills
  automatically once `data/raw/flood_risk_real.csv` exists.

### Task 8 — No overclaiming
- **DONE** Every artefact states the simulated-data caveat: report headline, audit report,
  validation report, dashboard banner, `docs/PROVENANCE.md`, and the ledger above.
- **DONE** `docs/REAL_DATA_SOURCES.md` §5 gives the exact sentence that may be used now and
  the one that may not.

### Task 9 — Architecture preserved
- **DONE** No existing module was replaced. Changes are additive plus three surgical edits:
  `train.py` (save all candidates), `requirements.txt` (notebook extra), README/report text.
- **DONE** This ledger.

---

## Pending

| # | Task | Why it is pending | What unblocks it |
|---|---|---|---|
| 1 | Download the four primary products and build `data/raw/flood_risk_real.csv` | Each needs a free account (Earthdata, CDS, Earth Engine) and tens of GB | `docs/REAL_DATA_SOURCES.md` §1–3; then `scripts/build_dataset.py --validate` |
| 2 | Re-run training on real data | Depends on #1 | `python scripts/run_training.py --data data/raw/flood_risk_real.csv` |
| 3 | Fill the real-world column of the validation report | Depends on #2 | `python scripts/validate_generalization.py` (auto-detects the real CSV) |
| 4 | Re-tune the decision threshold inside each validation fold | The study currently scores at 0.5 for comparability; production tuning would be per-fold | extend `validation.run_scheme` with an out-of-fold threshold search |
| 5 | Spatial block split (buffer between train and test cells) | Neighbouring cells share rainfall, so even leave-station-out can leak; needs a real grid | `real_data.spatial_group_splits` + a buffer helper once coordinates span a real grid |
| 6 | Extend the label source past 2018 | GFD stops in 2018; 2019–2024 events must come from DFO/EM-DAT | DFO CSV is public; EM-DAT needs an academic account |
| 7 | Start and visually check the Streamlit dashboard | It has never been launched in this environment | `streamlit run app/streamlit_app.py` |
| 8 | Re-render the PPTX with the validation result | The deck predates figure 21 | `python scripts/make_diagrams_and_deck.py` |
| 9 | Optional: install `tabulate` | Only needed if you call `DataFrame.to_markdown()` yourself | `pip install tabulate` |

---

## Phase 4 — real-data integration (completed to pilot stage)

| # | Task | State |
|---|---|---|
| 1 | Study boundary and basins | Done — `docs/STUDY_AREA.md`, 528 cells of 0.1 deg inside the HP polygon |
| 2 | Data acquisition | Partial, honestly — GFD event 3164, HydroSHEDS, AWS terrain tiles and ERA5-Land (Open-Meteo) downloaded and hashed; IMERG, ESA CCI SM and the CDS ERA5-Land endpoints blocked by missing credentials and recorded as failures |
| 3 | Alignment and provenance | Done — daily rows on a 0.1 deg grid, 24 h antecedent windows, per-column `*_source` fields, SHA-256 in `data/processed/flood_risk_real_meta.json` |
| 4 | Label construction | Done, with a finding — GFD labels for this event are 86% high-altitude snow/ice water detection; raw and elevation-screened label columns both shipped, documented as such |
| 5 | `data/processed/flood_risk_real.csv` | Done — 8,448 rows, 528 cells, 39 + 3 columns, zero missing values |
| 6 | Quality, real-data and provenance reports | Done — `reports/REAL_DATA_REPORT.md`, `DATA_QUALITY_REPORT.md`, `DATA_PROVENANCE.md` |
| 7 | Spatial / temporal split configs | Done — `data/processed/flood_risk_real_splits.json` (leave-cell-out, latitude blocks, event-window temporal split); nothing fitted |

Still pending on real data, in priority order:

1. A second documented event year, so the prepared temporal split has something to separate.
2. A label source other than GFD (DFO archive, EM-DAT, state SDMA records) to estimate label noise.
3. Credentials for IMERG (Earthdata) and CCI soil moisture (CDS), so rainfall and soil state are independent and sub-daily.
4. Only after that: training, and only then any comparison against the simulated-data SVM.

---

## Phase 4.5 — multi-event expansion (completed to a two-event sample)

| # | Task | State |
|---|---|---|
| 1 | Event discovery, four candidates | Done — July 2023, August 2023 and Uttarakhand 2013 are documented but have **no** satellite extent in any reachable product; the "August 2005" premise was refuted (HP's 2005 floods are June-July) |
| 2 | Satellite screening | Done — all 913 GFD archive date spans tested for overlap; bundled metadata read by HTTP range without downloading GeoTIFFs |
| 3 | Separate label columns | Done — `raw_flood_label`, `verified_flood_label`, `label_confidence`, `snow_ice_flag`, `cloud_contamination_flag`, with the screen-rejection accounting in `reports/LABEL_QUALITY_REPORT.md` |
| 4 | Independent verification | Done for what exists — DFO metadata, HPSDMA, NIDM archival record, HP SDMP, IMD reports; each event's evidence is in `reports/EVENT_COMPARISON.md` |
| 5 | Merging | Done — `data/processed/multi_event_dataset.csv`, 35,376 rows, 2 events, preserved event/location/source/resolution/methodology columns |
| 6 | Splits | Done — leave-one-event-out (2 folds), leave-one-location-out (5 folds), temporal by event start; nothing trained |
| 7 | Reports | Done — `MULTI_EVENT_REPORT.md`, `LABEL_QUALITY_REPORT.md`, `EVENT_COMPARISON.md` |

Still open on real data: a third event (needs a Sentinel-1 / Copernicus EMS / NRSC extent source), IMERG and CCI credentials, and only then any training.

---

## Phase 4.6 — independent Sentinel-1 extent (completed)

| # | Task | State |
|---|---|---|
| 1 | Alternative satellite sources | Screened: Sentinel-1 RTC (used), Copernicus EMS (0 India activations, verified by listing all 268), HDX EOS-RS FPM (Delhi/Haryana only), Earthdata / CDS / GEE (credentials), Landsat (optical, cloud), Bhuvan (no machine-readable extent) |
| 2 | Scene dates and coverage | 49 granules, 2023-06-27 to 2023-08-17, 10 m native, 94.4% coverage of the state on both passes |
| 3 | Flood extent extraction | Block-mean VV change detection at 200 m, -17 dB water, 3 dB drop, slope and nival masks |
| 4 | Verification methodology | Four confidence classes with fixed numeric rules in `reports/THIRD_EVENT_VALIDATION.md` |
| 5 | Cross-reference | IMD/SEOC/PDS records carried in every row; detection-to-named-town distances computed |
| 6 | Confidence levels | 1 Confirmed, 17 Probable, 47 Uncertain, 991 Rejected across 1,056 cell-event pairs |
| 7 | Preservation | Phase 4 and 4.5 datasets and all models untouched |
| 8 | Reports | `INDEPENDENT_EVENT_REPORT.md`, `SATELLITE_DATA_REPORT.md`, `THIRD_EVENT_VALIDATION.md` |

Still open: a second sensor on the same dates to promote Probable to Confirmed, district-level damage points with coordinates, and sub-200 m aggregation over the flood corridors.

---

## One-paragraph summary

The pipeline is audited and internally consistent: 16,800 labelled rows, zero unintended
missing values, no leakage in the modelling path, all seven models persisted, metrics
reproduce bit-for-bit, importance covers only genuine features, SHAP runs, and the notebook
executes end to end. What it still is **not** is evidence about real flash floods — the data
is simulated, the random split measures interpolation, and the generalisation protocol is
built and verified but has nothing real to measure yet. That is exactly the state described
by the pending table above.

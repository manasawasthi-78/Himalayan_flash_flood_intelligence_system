# Project Audit Report

**Generated:** 2026-11-15T16:05:41  
**Checks:** 29 — ✅ PASS 25, ⚠️ WARN 4

> Reminder: all metrics in this project come from a **simulated** dataset
> (`is_synthetic = 1`). They audit the pipeline, not real-world skill.

## Findings

| Group | Check | Status | Evidence |
|---|---|---|---|
| deps | core dependencies importable | ✅ PASS | 14/14 OK |
| deps | optional: tabulate (pandas.to_markdown) | ⚠️ WARN | not installed — `DataFrame.to_markdown()` would raise ImportError; the project's own markdown writers are used instead, so nothing is broken |
| deps | all library modules import | ✅ PASS | 15 modules, 11 scripts |
| files | expected files present | ✅ PASS | 43/43 present |
| files | figures generated | ✅ PASS | 20 PNG(s), e.g. 01_missing_values.png, 02_class_balance.png |
| files | figure 16 (native importance) | ⚠️ WARN | not produced: the winning model (SVM) has no native feature_importances_; permutation importance is used instead (figure 17) |
| data | row count | ✅ PASS | 16,800 rows (expected 16,800) |
| data | required columns | ✅ PASS | 23 columns; modelled features 13+1 |
| data | label is binary | ✅ PASS | unique values [np.int64(0), np.int64(1)]; positive rate 0.1902 |
| data | no missing in identifiers/label | ✅ PASS | 0 missing cells among ['event_id', 'observation_date', 'location_name', 'state', 'data_source', 'flood_within_window'] |
| data | missing values within design limits | ✅ PASS | by-design NaNs (imputed inside the pipeline): soil_moisture_pct=4.1%; humidity_pct=2.5%; temperature_c=2.0% |
| data | total missing cells (informational) | ✅ PASS | 2,165 cells (0.56% of all cells) — handled by SimpleImputer(median) fitted on training folds only |
| data | duplicate rows | ✅ PASS | 0 duplicates |
| leakage | target excluded from features | ✅ PASS | flood_within_window is not among the 22 input columns |
| leakage | no single feature explains the label | ✅ PASS | max |spearman| = 0.594 (rainfall_intensity_mm_hr); next: 0.573 (cumulative_rainfall_mm) |
| leakage | feature engineering does not touch the label | ✅ PASS | features.py contains no reference to the target column |
| leakage | train/test rows disjoint | ✅ PASS | 0 shared indices of 13,440/3,360 |
| leakage | spatial leakage in the random split | ⚠️ WARN | 14/14 stations appear in BOTH halves — a random split measures interpolation, not transfer to a new location (see reports/VALIDATION_REPORT.md) |
| leakage | temporal leakage in the random split | ⚠️ WARN | 10/10 years appear in BOTH halves (train and test rows interleave in time) |
| models | all models saved | ✅ PASS | 7 bundles in models/candidates/ (decision_tree, gradient_boosting, k_nearest_neighbors, logistic_regression, random_forest, svm__rbf, xgboost) |
| models | model bundles load | ✅ PASS | 7/7 load with pipeline+threshold |
| models | saved bundle serves predictions | ✅ PASS | SVM (RBF), threshold 0.27, probabilities [0.026, 0.021, 0.015, 0.025, 0.023] |
| models | metrics reproduce from the saved bundle | ✅ PASS | max |Δ| = 0.00e+00 on recall (recall 0.9139, AUC 0.9637) |
| models | deterministic training | ✅ PASS | two runs with random_state=42 give bit-identical probabilities |
| explain | importance lists only genuine features | ✅ PASS | 14 features, all within the modelled set |
| explain | importance covers the full feature set | ✅ PASS | 14/14 modelled features ranked |
| explain | SHAP explainability | ✅ PASS | figure present (92 KB); method: PermutationExplainer (model-agnostic); 15 features |
| notebook | notebook parses | ✅ PASS | 44 cells (27 code) |
| notebook | notebook executed without errors | ✅ PASS | 25/27 code cells have outputs; 0 error output(s) |

## Interpretation of the warnings

- **optional: tabulate (pandas.to_markdown)** — not installed — `DataFrame.to_markdown()` would raise ImportError; the project's own markdown writers are used instead, so nothing is broken
- **figure 16 (native importance)** — not produced: the winning model (SVM) has no native feature_importances_; permutation importance is used instead (figure 17)
- **spatial leakage in the random split** — 14/14 stations appear in BOTH halves — a random split measures interpolation, not transfer to a new location (see reports/VALIDATION_REPORT.md)
- **temporal leakage in the random split** — 10/10 years appear in BOTH halves (train and test rows interleave in time)

## Notes

- `WARN` on spatial/temporal leakage is **expected and intentional**: the main
  experiment uses a random split for comparability with the literature. The
  generalisation study in `reports/VALIDATION_REPORT.md` quantifies the optimism
  that this introduces, which is why both are reported.
- Missing values in six sensor columns are by design (they exercise the cleaning
  and imputation path). They are imputed inside the pipeline on training folds
  only, so they cannot leak.
- `data/raw/flood_risk_real.csv` is absent: no real-data validation has been run.
  See `docs/REAL_DATA_SOURCES.md` for the procedure and `docs/PROVENANCE.md` for
  what may be claimed.
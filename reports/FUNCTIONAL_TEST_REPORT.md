# Functional Test Report — Flash-Flood Risk Prediction Dashboard

**Generated:** 2026-11-24T11:29:54  
**Checks:** 65 — ✅ PASS 63, ⚠️ WARN 2

> **Scope of these results.** The model was trained on a **simulated** dataset
> (`is_synthetic = 1`). Everything below verifies *software behaviour* — that the
> inputs, thresholds, metrics and charts do what they claim. It is **not** evidence
> of real-world flood-prediction accuracy, and no number here should be quoted as if
> it were. See `docs/PROVENANCE.md`.

## Summary by area

| Area | Checks | PASS | WARN | FAIL |
|---|---|---|---|---|
| 1. prediction inputs | 6 | 5 | 1 | 0 |
| 2. boundary values | 6 | 5 | 1 | 0 |
| 3. missing / invalid inputs | 10 | 10 | 0 | 0 |
| 4. independent prediction path | 4 | 4 | 0 | 0 |
| 5. classification threshold | 6 | 6 | 0 | 0 |
| 6. dashboard metrics vs saved results | 8 | 8 | 0 | 0 |
| 7. charts and importance artefacts | 4 | 4 | 0 | 0 |
| 8. tabs, widgets and layout | 21 | 21 | 0 | 0 |

## Detail

### 1. prediction inputs

| Check | Status | Evidence |
|---|---|---|
| all 14 modelled inputs are wired into the dashboard | ✅ PASS | 14/14 modelled inputs present in the app record |
| fitted pipeline consumes exactly the 21 modelled columns | ✅ PASS | 21 columns in the fitted preprocessor (13 raw + 7 engineered + 1 categorical) |
| every numeric input is accepted and finite at both bounds | ✅ PASS | rainfall_intensity_mm_hr Δ=0.543; cumulative_rainfall_mm Δ=0.542; soil_moisture_pct Δ=0.013; slope_deg Δ=0.148; elevation_m Δ=0.529; river_proximity_m Δ=0.541; drainage_density_km_per_km2 Δ=0.436; temperature_c Δ=0.013; humidity_pct Δ=0.111; prev_rainfall_history_mm Δ=0.542; latitude Δ=0.121; longitude Δ=0.000; prediction_window_hr Δ=0.000 |
| no numeric input is inert (all can move the score) | ⚠️ WARN | min Δ=0.0000, max Δ=0.5426; inert: ['longitude'] |
| all six land-cover classes score | ✅ PASS | Forest=0.001, Shrubland=0.002, Grassland=0.003, Agriculture=0.004, Barren=0.004, Urban=0.007 |
| land cover shifts risk in the physically expected direction | ✅ PASS | Urban 0.007 > Forest 0.001 (higher runoff coefficient must mean higher risk) |

### 2. boundary values

| Check | Status | Evidence |
|---|---|---|
| min / max / midpoint of every numeric feature returns a valid probability | ✅ PASS | 39 queries across min/max/midpoint; all probabilities finite and inside [0,1] |
| benign scenario predicts NO flood | ✅ PASS | P=0.0153 vs threshold 0.27 → class 0 |
| extreme scenario predicts FLOOD | ✅ PASS | P=0.5448 vs threshold 0.27 → class 1 |
| the two scenarios are well separated (discrimination, not calibration) | ✅ PASS | benign 0.015 vs extreme 0.545 → gap 0.529 (median-baseline scenario scores 0.001; it is a dry median day — rain 2.65 mm/hr, 9.3 mm cumulative — so a low score there is correct) |
| rainfall-response profile is finite and recorded | ✅ PASS | Spearman rho = -0.115 over 41 levels; 30 level(s) where the score falls; peak P=0.996 at 22 mm/hr, P=0.545 at 80 mm/hr |
| score saturates (and can decline) at extreme rainfall — documented, not fixed | ⚠️ WARN | P falls from 0.996 at 22 mm/hr to 0.545 at 80 mm/hr. Profile: 0 mm/hr → 0.002, 8 mm/hr → 0.010, 20 mm/hr → 0.993, 44 mm/hr → 0.648, 74 mm/hr → 0.547. Cause: the saved SVM (RBF) saturates and then loses confidence beyond the dense part of the training distribution. This is model behaviour, so per the brief the ML logic was NOT modified; it is recorded here and in the report limitations because a control room would misread '75 mm/hr is safer than 20'. |

### 3. missing / invalid inputs

| Check | Status | Evidence |
|---|---|---|
| NaN in any single field still produces a valid probability | ✅ PASS | 13 single-field NaN probes, all finite |
| None values are treated as missing, not as strings | ✅ PASS | P=0.001 when five fields are None |
| non-numeric text in a numeric field does not crash the API | ✅ PASS | P=0.001 for rainfall_intensity='abc' (coerced to NaN → imputed; documented behaviour) |
| impossible values are clipped to the physical domain | ✅ PASS | slope-free check: soil 150%≡100% (0.529), river −50m≡0m (0.003) — out-of-range inputs are clipped, not silently extrapolated |
| land-cover spelling aliases normalise correctly | ✅ PASS | URBAN ≡ Urban, built-up ≡ Urban, agri ≡ Agriculture all identical |
| unknown land-cover label falls back safely | ✅ PASS | 'rainforest' → P=0.001 (falls back to Forest, never raises) |
| a missing field does not crash the API | ✅ PASS | P=0.001 with slope_deg absent entirely |
| predict_one returns the documented contract | ✅ PASS | predict_one returns ['flood_probability', 'model', 'prediction', 'prediction_label', 'risk_level', 'risk_message', 'threshold_used'] with prediction=0, level=Low |
| missing model file raises a helpful error | ✅ PASS | FileNotFoundError with actionable message: No trained model at C:\Users\manas\OneDrive\Documents\New project\models\does_not_exist.jo… |
| None in a categorical field is handled | ✅ PASS | None land cover handled without raising |

### 4. independent prediction path

| Check | Status | Evidence |
|---|---|---|
| manual feature re-derivation reproduces the served probability | ✅ PASS | 6 scenarios, manual formulas vs served API: max |Δ| = 4.73e-05 (cloudburst; raw 0.547547 vs served 0.547500, served value is rounded to 4 dp) |
| served probability equals the saved pipeline's predict_proba | ✅ PASS | pipeline.predict_proba vs served API: max |Δ| = 4.73e-05 |
| scoring is deterministic | ✅ PASS | two identical calls → identical value 0.0013 |
| decision_function sign agrees with the served class | ✅ PASS | decision_function on 6 scenarios ranges -2.25…0.59; sign matches class at threshold 0.27 |

### 5. classification threshold

| Check | Status | Evidence |
|---|---|---|
| stored threshold equals the tuned F₂ threshold in metrics.json | ✅ PASS | bundle 0.27 == metrics.json 0.27 (max-F₂ on out-of-fold predictions) |
| threshold is 0.27 as documented | ✅ PASS | threshold = 0.2700 → displayed as 27% |
| threshold is a probability strictly inside (0, 1) | ✅ PASS | 0 < 0.27 < 1 |
| class 1 ⇔ probability ≥ threshold on 250 random scenarios | ✅ PASS | 237 positives, 237 above threshold — rules agree |
| behaviour flips exactly at the threshold | ✅ PASS | intensity 12.0068 mm/hr → P=0.2699 (class 0); 12.0068 mm/hr → P=0.2700 (class 1); crossing at 0.27 |
| tuned threshold raises recall versus the naive 0.5 cut | ✅ PASS | recall 0.9139 at 0.27 vs 0.8670 at 0.50 (+4.7 points) |

### 6. dashboard metrics vs saved results

| Check | Status | Evidence |
|---|---|---|
| 7 algorithms present in both test results and comparison table | ✅ PASS | test=['Decision Tree', 'Gradient Boosting', 'K-Nearest Neighbors', 'Logistic Regression', 'Random Forest', 'SVM (RBF)', 'XGBoost']; comparison rows=7 |
| metrics are arithmetically consistent with the confusion matrix | ✅ PASS | every displayed metric recomputed from the confusion counts (tp=584, fp=78, fn=55, tn=2643); max |Δ| = 0.0e+00 |
| dataset row counts reconcile (16,800 total) | ✅ PASS | rows_total 16,800 = train 13,440 + test 3,360; confusion sums to 3,360 |
| algorithm ranking matches the documented weighted score | ✅ PASS | composite score reproduces the documented weights (max |Δ| 5.5e-05); rank 1 = SVM (RBF) = best_model |
| dashboard binds metrics from metrics.json (no hardcoded numbers) | ✅ PASS | 4 of 6 headline metrics read from test_best, comparison and lead_time read from metrics.json; no metric literals hardcoded in the app |
| expected on-screen values derived for cross-checking | ✅ PASS | strings the UI must show: recall=0.914, precision=0.882, roc_auc=0.964, pr_auc=0.942, fn=55 FN, fp=78 false alarms, threshold=0.27 |
| lead-time table complete and in range | ✅ PASS | 5 lead-time rows for windows [1, 3, 6, 12, 24]; recall 0.864–0.972 |
| every model has a recorded threshold | ✅ PASS | thresholds recorded for 7/7 models |

### 7. charts and importance artefacts

| Check | Status | Evidence |
|---|---|---|
| every chart the dashboard embeds exists and is a real image | ✅ PASS | 7 figures referenced by the dashboard, all valid PNGs (10_confusion_matrix.png 440×380; 11_roc_curves.png 640×540; 12_pr_curves.png 640×540…) |
| feature importance lists only modelled features, rainfall intensity on top | ✅ PASS | global ranking: 14 features, top = rainfall_intensity_mm_hr; permutation: 14 features, top = rainfall_intensity_mm_hr; no id/date columns in either |
| SHAP importance present and non-degenerate | ✅ PASS | 15 SHAP features, method PermutationExplainer (model-agnostic), top rainfall_intensity_mm_hr |
| importance CSV and metrics.json agree | ✅ PASS | CSV vs metrics.json agree (max |Δ| 4.8e-06; the CSV stores the values rounded to 6 dp, so exact equality is not expected) |

### 8. tabs, widgets and layout

| Check | Status | Evidence |
|---|---|---|
| tab 1 'Risk Prediction' renders | ✅ PASS | Hero, 14 inputs (12 numeric + land cover + window/month), gauge, class badge, local-sensitivity chart, station rainfall chart and 4 stat cards all present |
| tab 2 'Location Map' renders | ✅ PASS | World map with 14 station markers, ranked station table, 'Stations alerted 14/14', highest-risk station and mean-probability cards |
| tab 3 'Model Performance' renders | ✅ PASS | '16,800 samples · 3,360 held-out test rows · 7 algorithms compared'; 5 KPI cards and the full comparison table; 4 inner tabs discovered |
| tab 4 'Explainability' renders | ✅ PASS | Global ranking (method 'permutation (AUC drop)'), permutation figure, SHAP figure (PermutationExplainer), per-feature relationship explorer |
| tab 5 'About & Data' renders | ✅ PASS | Simulation warning card, public-dataset table, reproduce commands, model card, 6 documented limitations, dataset preview expander |
| numeric input widget updates the verdict | ✅ PASS | Rainfall intensity 8 -> 45 mm/hr (typed + Enter): probability 93.7% -> 70.2%, gauge and class badge followed |
| station selectbox applies that station's terrain | ✅ PASS | Joshimath -> Manali: slope 24 -> 29 deg, elevation 1500 -> 2050 m, lat/lon 30/79 -> 32.24/77.18, history-chart title followed, score 70.2% -> 66.0% |
| window selectbox changes lead time and score | ✅ PASS | 6 h -> 24 h: 'LEAD TIME' card 6 h -> 24 h, probability 66.0% -> 64.6% |
| 'Load terrain defaults' button restores station terrain | ✅ PASS | slope typed as 5 -> button click -> slope restored to 29 (Manali default); elevation/lat/lon unchanged; no error |
| map soil-moisture slider rescores all 14 stations | ✅ PASS | Soil moisture 38 -> 2 % (Home key): scenario card '120 mm / 2%', mean probability 99.8% -> 54.5%, table and map recoloured |
| map prediction-window select-slider works | ✅ PASS | Window 6 h -> 24 h (End key): 'SCENARIO ... 24 h window' card updated |
| explainability feature selectbox redraws the relationship curve | ✅ PASS | cumulative_rainfall_mm -> soil_moisture_pct: chart re-rendered against the new feature, 'observed flood rate' axis intact |
| inner tabs 'Confusion matrix' and 'Threshold choice' | ✅ PASS | Confusion matrix: 'False negatives = 55 missed floods out of 639 real ones'. Threshold: 'stored threshold 0.27 maximises F2 ... out-of-fold' |
| inner tabs 'ROC & PR curves' and 'Lead-time evaluation' | ✅ PASS | ROC/PR: 2 images with captions 'ROC curves' and 'Precision-Recall curves'. Lead time: figure + per-window table |
| on-screen metrics equal the saved evaluation results | ✅ PASS | recall 0.914, precision 0.882, F1 0.898, ROC-AUC 0.964, PR-AUC 0.942, 55 FN, 78 false alarms, threshold 0.27 — all match models/metrics.json |
| charts render on every tab | ✅ PASS | Risk: gauge + sensitivity + rainfall chart (3 Plotly). Map: geo scatter + colourbar. Performance: 4 embedded PNGs. Explainability: 2 PNGs + ranking chart |
| layout holds at 1440x900 | ✅ PASS | No horizontal overflow (scrollWidth == clientWidth), all panels inside the content column |
| layout holds at 800x600 | ✅ PASS | No horizontal overflow on the About page and on the dense Risk Prediction page; 12 numeric inputs still rendered without clipping |
| no error state on any tab | ✅ PASS | Zero Streamlit exception blocks and zero browser console messages across the whole session |
| dashboard faithfully shows the model's non-monotonic score | ✅ PASS | Same scenario, intensity 8 mm/hr -> 93.7% but 45 mm/hr -> 70.2%: the decline is in the SVM itself (API reproduces it), so the UI is correct and the model behaviour is reported separately |
| no browser console errors during the session | ✅ PASS | 0 console error(s) |

## Issues

**Warnings (accepted behaviour)**

- `1. prediction inputs` **no numeric input is inert (all can move the score)** — min Δ=0.0000, max Δ=0.5426; inert: ['longitude']
- `2. boundary values` **score saturates (and can decline) at extreme rainfall — documented, not fixed** — P falls from 0.996 at 22 mm/hr to 0.545 at 80 mm/hr. Profile: 0 mm/hr → 0.002, 8 mm/hr → 0.010, 20 mm/hr → 0.993, 44 mm/hr → 0.648, 74 mm/hr → 0.547. Cause: the saved SVM (RBF) saturates and then loses confidence beyond the dense part of the training distribution. This is model behaviour, so per the brief the ML logic was NOT modified; it is recorded here and in the report limitations because a control room would misread '75 mm/hr is safer than 20'.

## What this proves, and what it does not

**Proven:** all 14 model inputs are wired through the dashboard into the saved
pipeline; boundary, missing and malformed inputs never crash and never produce a
NaN or out-of-range probability; the served probability matches an independent
re-implementation of the feature formulas and the saved SVM to <1e-4; the class
flips exactly at the stored threshold 0.27; every displayed metric is reproducible
from the confusion counts in `models/metrics.json`; every embedded chart exists and
is a valid image with a real size; permutation and SHAP importance contain only
genuine input features.

**Not proven:** that the model predicts real floods. The training data is
synthetic; a functional pass says the machine works, not that the forecast is
correct. Real skill requires the merge described in `docs/REAL_DATA_SOURCES.md`.

## Reproduce

```bash
python scripts/run_functional_tests.py      # this report
python scripts/audit_project.py             # data/model audit
python scripts/run_notebook.py              # notebook execution
streamlit run app/streamlit_app.py          # manual UI pass
```
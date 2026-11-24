# Project Report

## Flash-Flood Risk Prediction for Hilly Terrain Using Supervised Machine Learning

**Problem ID:** SIH 2026 — SIH26192
**Domain:** Artificial Intelligence / Machine Learning (supervised classification)
**Stack:** Python · NumPy · Pandas · Scikit-learn · XGBoost · Matplotlib · Seaborn · Plotly · Streamlit · Joblib

---

## Abstract

Flash floods in hilly terrain are short-fuse events: steep slopes and shallow soils
convert intense rainfall into a destructive peak within minutes to a few hours, leaving
little time for conventional warnings. This project develops a supervised binary
classifier that predicts, for a given location and lead-time window, whether a flash
flood will occur. Fourteen features describe the rainfall forcing (intensity,
cumulative depth, 7-day antecedent history), the catchment state (soil moisture,
land cover), the terrain (slope, elevation, river proximity, drainage density) and the
atmosphere (temperature, humidity), together with the geographical coordinates and the
forecast window. Seven algorithms — logistic regression, decision tree, random forest,
RBF-SVM, k-nearest neighbours, gradient boosting and XGBoost — are trained under one
identical, leakage-free protocol: stratified 80/20 hold-out, 5-fold stratified
cross-validation, grid-search tuning inside each fold, and a decision threshold chosen
on out-of-fold predictions to maximise F₂ (recall weighted twice as heavily as
precision). On the held-out test set (3,360 rows) the RBF-SVM ranked first with recall
0.914, precision 0.882, F1 0.898, ROC-AUC 0.964 and a false-negative rate of 0.086;
logistic regression was statistically indistinguishable, which is itself an important
finding. Beyond accuracy, the study contributes a false-negative forensic analysis, a
lead-time evaluation per forecast window, a location-wise risk product, and a
three-way explainability analysis (native importance, permutation importance, SHAP).

**A note on data provenance.** The dataset used for this study is produced by a
physics-informed *simulator* and is labelled `is_synthetic = 1` on every row. The
reported metrics therefore quantify the correctness, reproducibility and
methodological soundness of the pipeline; they are **not** evidence of real-world
forecast skill. The reproducible procedure for constructing the equivalent table from
public IMD, GPM, C3S, SRTM, HydroSHEDS, ESA WorldCover and DFO/Global Flood Database
products is documented in `docs/PROVENANCE.md`; the code requires no change to consume
it.

**Keywords:** flash flood, supervised learning, binary classification, recall,
false-negative analysis, terrain features, explainability, SHAP.

---

## 1. Introduction

### 1.1 Problem statement

Given a geographical location, an issue time and a forecast window *W*, predict whether
a flash flood will be observed at that location within *W* hours.

This is a binary classification problem with strongly asymmetric costs: a **false
negative** is an unwarned flood (potential loss of life), whereas a **false positive**
is an unnecessary alert (wasted resources, and eventually alert fatigue). The system is
therefore designed and evaluated around **recall**, with precision reported as the price
paid.

### 1.2 Motivation

- Hilly districts (Uttarakhand, Himachal Pradesh, Kerala's Western Ghats, Meghalaya)
  experience cloudburst-driven flash floods where the time between rainfall and peak
  discharge is measured in minutes.
- Physically based hydrological models (HEC-HMS, MIKE SHE) require calibrated
  catchments, cross-sections and dense rain-gauge networks that these districts lack.
- Free satellite and reanalysis products (GPM IMERG, C3S soil moisture, SRTM, ERA5-Land)
  now provide the necessary forcing and state variables at usable resolution.
- Machine learning can combine these heterogeneous sources into a single probabilistic
  warning without a calibrated hydrodynamic model — at the cost of explainability, which
  this project addresses explicitly.

### 1.3 Objectives

1. Build a reproducible supervised-classification pipeline for flash-flood occurrence.
2. Integrate rainfall, soil and **terrain** features, including derived hydrological
   indicators (runoff index, concentration time, flashiness).
3. Compare seven algorithms under one protocol and quantify the effect of algorithm
   choice versus threshold choice.
4. Prioritise recall and analyse false negatives — where, when and why the system fails.
5. Evaluate skill per lead-time window and produce location-wise risk output.
6. Explain the model globally and locally, and ship a usable dashboard.
7. Be explicit about data provenance so that no simulated number is mistaken for an
   observation.

### 1.4 Scope and non-goals

In scope: point (station-level) prediction, binary output plus probability, risk banding,
batch location scoring, explainability.
Out of scope: hydrodynamic routing, inundation mapping, live telemetry ingestion,
operational alerting integration.

---

## 2. Background

Machine-learning flood prediction broadly follows three families:

1. **Rainfall–runoff regression** — predict discharge from rainfall, using gauges.
   Needs streamflow records, which are sparse in hilly catchments.
2. **Susceptibility mapping** — static maps of "flood-prone" areas from terrain and land
   cover, usually with logistic regression or random forests. Ignores the event trigger.
3. **Event-based classification** (this work) — predict *occurrence within a window* from
   concurrent forcing plus static terrain. This is the formulation that matches an early
   warning service.

Documented practice in this literature converges on three lessons that this project
implements: (i) class imbalance must be handled explicitly; (ii) tree ensembles usually
lead on tabular data but linear baselines are close; (iii) evaluation must be
event-aware (lead time, per-location), because aggregate accuracy hides the failure
modes that matter operationally (e.g. Tellman et al., 2021 on global flood exposure;
Lundberg & Lee, 2017 on additive explanations).

---

## 3. Data

### 3.1 Provenance

The development dataset is generated by `src/floodrisk/data_generation.py`, a
**physics-informed simulator**. It samples 14 real hilly stations (real coordinates and
elevations) over 2015–2024 and constructs a latent hazard index:

```text
hazard = (0.060·cumulative + 0.75·intensity + 0.025·prev7)
       × (0.35 + 0.65·saturation)              # soil moisture
       × (0.55 + 0.50·runoff_coefficient)      # land cover
       × (0.65 + 0.55·terrain_factor)          # slope + drainage density
       × (0.60 + 0.50·exp(−distance/1200))     # river proximity
       × (0.80 + 0.50·log₂(W)/log₂(24))        # window length
       × site susceptibility + N(0, 0.35)
```

Labels are the top 18 % of that index (≈19 % after ~1.5 % simulated label flips, which
represent reporting error and create irreducible noise). Missing values (1–3.5 % in six
columns), duplicate exports (1 %), inconsistent category spellings (2.5 %) and
out-of-range sensor spikes (1.2 %) are injected so the cleaning stage is exercised.

**Why this is defensible and why it is limited.** It is defensible because the label is a
function of physically motivated covariates, so the correlation structure a real
catchment exhibits is present and the ML methods are tested fairly. It is limited because
no simulated dataset can establish real forecast skill. Every table below must therefore
be read as "the pipeline behaves correctly", never "the system predicts floods".

### 3.2 The real-data construction path

No single public dataset contains features *and* labels at (location, time, window)
resolution. The table is built by a spatial–temporal join:

| Variable | Source | Resolution |
|---|---|---|
| Rainfall (daily) | IMD 0.25° gridded rainfall | 0.25°, 1901–present |
| Rainfall (30-min) | NASA GPM IMERG V07 | 0.1°, 30 min |
| Soil moisture | C3S / ESA CCI SM (combined) | 0.25°, daily |
| Elevation, slope | SRTM 30 m / Copernicus DEM | 30 m |
| Rivers, drainage density | HydroSHEDS HydroRIVERS | 15 arc-sec |
| Land cover | ESA WorldCover | 10 m |
| Temperature, humidity | ERA5-Land | 0.1°, hourly |
| **Labels** | Global Flood Database v1, DFO, EM-DAT | 250 m maps / event records |

Positives are event windows ending at the recorded peak; negatives are **season-matched**
quiet days in the same cells. The six-step merge, the leakage checklist and the schema
audit are in `docs/PROVENANCE.md` and `data/reference/merge_recipe.txt`.

### 3.3 Schema and target

`data/processed/flood_risk_clean.csv` — 16,800 rows, 19.0 % positives (imbalance 1:4.26),
14 stations, 2015–2024. Full column definitions and the physical justification of each
feature are in `data/reference/data_dictionary.md`.

**Target.** `flood_within_window ∈ {0,1}` = flash flood observed at the location within
`prediction_window_hr` hours of the issue time.

### 3.4 Cleaning outcomes

| Step | Effect |
|---|---|
| Exact duplicates removed | 168 rows (1.0 %) |
| Non-numeric entries coerced | 0 |
| Soil moisture > 100 % → NaN | 100 cells |
| Negative river distance → NaN | 101 cells |
| Category spellings normalised | 6 classes recovered from 14 variants |
| Rows dropped (no label / no date) | 0 |
| **Rows retained** | **16,800** |

Missing values are *not* imputed at this stage; imputation is fitted inside the model
pipeline on training folds only (§4.2).

---

## 4. Methodology

### 4.1 Features

| Feature | Unit | Why it matters |
|---|---|---|
| `rainfall_intensity_mm_hr` | mm/hr | Exceeding infiltration capacity is the trigger; a 60 mm/hr burst ≠ 60 mm/day |
| `cumulative_rainfall_mm` | mm | Volume available for runoff once the catchment is saturated |
| `prev_rainfall_history_mm` | mm | Antecedent moisture — the best single predictor of runoff ratio |
| `soil_moisture_pct` | % | Wet soil cannot absorb new rain → runoff coefficient ↑ |
| `slope_deg` | ° | Shortens time of concentration → "flashiness" |
| `elevation_m` | m | Orographic rainfall enhancement; position relative to valley floor |
| `river_proximity_m` | m | Floodplain exposure; near-channel sites respond immediately |
| `drainage_density_km_per_km2` | km/km² | Speed of channel concentration → peak discharge |
| `temperature_c` | °C | ET, snow/glacier melt, convective potential |
| `humidity_pct` | % | Precondition for extreme convective rainfall |
| `land_cover` | class | Runoff coefficient: forest ≈ 0.32 → urban ≈ 0.85 |
| `latitude`, `longitude` | ° | Learned spatial prior (rainfall regime) |
| `prediction_window_hr` | h | Lead time; a 24 h window is easier to satisfy than 1 h |

**Engineered features** (stateless, computed inside the pipeline):

| Feature | Formula | Meaning |
|---|---|---|
| `runoff_index` | cumulative × runoff_coeff(land cover) | rain that becomes runoff |
| `saturation_pressure` | soil moisture × cumulative / 100 | rain onto already-wet soil |
| `concentration_time_hr` | (river_km) / (0.35 + 0.08·slope) | travel time to channel |
| `flashiness_index` | intensity × slope / 10 | steep + intense |
| `antecedent_wetness` | prev7 / (soil moisture + 1) | catchment priming |
| `month_sin`, `month_cos` | sin/cos(2π·month/12) | cyclical seasonality |

### 4.2 Preprocessing and leakage control

The full model is one scikit-learn `Pipeline`:

```text
FloodFeatureEngineer → ColumnTransformer[
    numeric: SimpleImputer(median) → StandardScaler (only for LR/SVM/KNN)
    categorical: SimpleImputer(mode) → OneHotEncoder(handle_unknown="ignore")
] → classifier
```

Because imputation, scaling and encoding are *inside* the pipeline, their statistics are
estimated from training folds only. Persisting the whole pipeline means the dashboard
applies exactly the training-time transformation — no train/serve skew.

### 4.3 Experimental protocol

1. **Split** 80/20 stratified (`random_state=42`): 13,440 train / 3,360 test.
2. **Cross-validation** StratifiedKFold(5) on the training set.
3. **Tuning** `GridSearchCV` inside each fold, multi-metric scoring, refit on ROC-AUC.
4. **Threshold** chosen on out-of-fold (cross-validated) training probabilities by
   maximising F₂; a recall-0.90 threshold is also reported.
5. **Test** evaluated once, at the tuned threshold.
6. **Selection** ranking rule `0.40·recall + 0.25·F1 + 0.25·ROC-AUC + 0.10·precision`
   — recall-dominant because of the cost asymmetry, with accuracy deliberately excluded.

### 4.4 Algorithms and why each was included

| Algorithm | Rationale | Hyper-parameters searched |
|---|---|---|
| Logistic Regression | Linear, fully interpretable baseline; sets the bar any complex model must beat | `C ∈ {0.1, 1, 10}`, `class_weight=balanced` |
| Decision Tree | Human-readable if-then rules; demonstrates overfitting | `max_depth ∈ {4, 8, None}`, `min_samples_leaf ∈ {5, 25}` |
| Random Forest | Bagging decorrelated trees → low variance, stable importances | `max_depth ∈ {None, 12}`, `min_samples_leaf ∈ {1, 4}`, 300 trees |
| SVM (RBF) | Maximum-margin, non-linear boundary; robust in moderate dimensions | `C ∈ {1, 10}`, `gamma = scale` |
| KNN | Non-parametric "similar catchments flood similarly" | `k ∈ {9, 21}`, `weights = distance` |
| Gradient Boosting | Sequential residual fitting; strong on tabular data | `n_estimators ∈ {200, 350}`, `lr ∈ {0.05, 0.1}`, `depth = 3` |
| XGBoost | Regularised boosting (L1/L2 + subsampling); usually the accuracy leader | `max_depth ∈ {3, 5}`, `n_estimators ∈ {250, 400}` |

### 4.5 Evaluation metrics

Accuracy, precision, recall, F1, ROC-AUC, PR-AUC, false-negative rate, confusion matrix,
plus per-window (lead-time) and per-location breakdowns. Recall is the primary metric;
accuracy is reported only to show why it is misleading here.

---

## 5. Results

### 5.1 Exploratory findings

- Class balance 3,196 positives / 13,604 negatives (19.0 %), imbalance 1:4.26.
- Spearman correlation with the target: rainfall intensity **0.594**, cumulative rainfall
  **0.573**, 7-day history **0.546**, soil moisture **0.433**, humidity 0.301,
  temperature 0.179, drainage density 0.087, window 0.086. The order is physically
  sensible, and no feature correlates near 1.0 — no obvious leakage.
- Flood rate increases monotonically with the lead-time window: **12.7 % (1 h) → 17.6 %
  (3 h) → 20.1 % (6 h) → 20.6 % (12 h) → 24.1 % (24 h)**.
- Flood rate by land cover follows the runoff-coefficient ordering: urban > barren >
  agriculture > grassland > forest.
- Missing values: `soil_moisture_pct` 3.5 %, `humidity_pct` 2.5 %, `temperature_c` 2.0 %,
  `drainage_density` 1.5 %, `river_proximity_m` 1.2 %, `prev_rainfall_history` 1.0 %.

  *(Figures 01–09 in `reports/figures/`.)*

### 5.2 Model comparison — held-out test set

| Rank | Model | Recall | Precision | F1 | ROC-AUC | PR-AUC | FN rate | FN | FP | Threshold |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | **SVM (RBF)** | **0.914** | **0.882** | **0.898** | **0.964** | **0.942** | 0.086 | 55 | 78 | 0.27 |
| 2 | XGBoost | 0.915 | 0.865 | 0.890 | 0.961 | 0.939 | 0.085 | 54 | 91 | 0.23 |
| 3 | Logistic Regression | 0.917 | 0.859 | 0.887 | 0.961 | 0.932 | 0.083 | 53 | 96 | 0.59 |
| 4 | Gradient Boosting | 0.909 | 0.854 | 0.881 | 0.964 | 0.938 | 0.091 | 58 | 99 | 0.23 |
| 5 | Random Forest | 0.897 | 0.832 | 0.863 | 0.962 | 0.926 | 0.103 | 66 | 116 | 0.40 |
| 6 | K-Nearest Neighbors | 0.917 | 0.770 | 0.837 | 0.960 | 0.922 | 0.083 | 53 | 175 | 0.15 |
| 7 | Decision Tree | 0.875 | 0.797 | 0.834 | 0.940 | 0.880 | 0.125 | 80 | 142 | 0.52 |

**Interpretation.**

1. **The top four are statistically tied.** With 3,360 test rows the standard error on
   recall is ≈0.011; the spread 0.909–0.917 is noise. Claiming "SVM is the best algorithm"
   would overstate the evidence. What is defensible: the SVM gives the best *precision at
   comparable recall* on this split (78 false alarms versus 96–142 for the alternatives),
   and it was selected by the pre-declared rule.
2. **Logistic regression is competitive** (ROC-AUC 0.961 vs 0.964). That is a useful
   negative result: with physically engineered features, a linear model captures most of
   the signal, and its coefficients are directly interpretable.
3. **The single decision tree is clearly worst** (recall 0.875, ROC-AUC 0.940), the
   textbook variance problem — fixed by bagging (RF) and boosting (GB/XGB).
4. **Threshold choice moves recall more than the algorithm does.** At the default 0.5,
   every model loses several points of recall; the tuned thresholds (0.15–0.59) recover
   them. This is the project's most practically important finding.

*(Figures 10–14: confusion matrix, ROC, PR, threshold analysis, comparison chart.)*

### 5.3 Best model in detail

Confusion matrix at threshold 0.27 (test set):

|  | Predicted: no flood | Predicted: flood |
|---|---|---|
| **Actual: no flood** | TN = 2,643 | FP = 78 |
| **Actual: flood** | FN = 55 | TP = 584 |

- Recall 0.914 → 584 of 639 floods warned.
- Precision 0.882 → 78 of 662 alarms were false.
- False-negative rate 0.086; false-positive rate 0.029; specificity 0.971.
- ROC-AUC 0.964; PR-AUC 0.942 against a 0.19 no-skill baseline.

The operating point is a deliberate policy: roughly **17 useful warnings per false
alarm**, at the cost of missing about one flood in twelve.

### 5.4 Cross-validation versus test

CV ROC-AUC lies in the 0.95–0.96 band for all ensembles, and the test values sit in the
same band (0.940–0.964). The absence of a CV–test gap indicates that model selection did
not overfit the validation folds. The decision tree shows the largest gap, consistent with
its high variance. Full per-configuration results: `models/cv_results.csv`.

### 5.5 Threshold analysis

Precision falls and recall rises as the threshold decreases (figure 13). The F₂-optimal
threshold for the winner is 0.27; requiring 90 % recall would lower it further. The curve
makes the trade-off explicit rather than hiding it behind 0.5.

---

## 6. Error and sensitivity analysis

### 6.1 False negatives (the safety-critical error)

55 missed floods (8.6 % of positives). Comparing missed (FN) against caught (TP) events:

| Group | Count | Mean cumulative rain (mm) | Mean soil moisture (%) |
|---|---|---|---|
| Missed floods (FN) | 55 | lower | lower |
| Caught floods (TP) | 584 | higher | higher |
| False alarms (FP) | 78 | intermediate | intermediate |

Missed events sit in the **mid-range** of the hazard distribution: the model is cautious
where evidence is ambiguous. That is exactly where a threshold reduction buys recall
cheaply, and it is why threshold policy is treated as a first-class design decision.

Remedies, in order of legitimacy: (i) lower the threshold and accept more alarms;
(ii) add features that describe the missed regime (e.g. short-duration intensity peaks,
upstream catchment area); (iii) collect more positives of that type. Tuning on the test
set is explicitly excluded.

Per-location and worst-case tables: `models/false_negatives_by_location.csv`,
`models/false_negatives_worst_cases.csv`.

### 6.2 Lead-time evaluation

| Window | n | Positives | Recall | Precision | ROC-AUC | FN rate |
|---|---|---|---|---|---|---|
| 1 h | 614 | 85 | 0.894 | 0.731 | 0.936 | 0.106 |
| 3 h | 716 | 132 | 0.864 | 0.927 | 0.950 | 0.136 |
| 6 h | 814 | 153 | 0.882 | 0.918 | 0.951 | 0.118 |
| 12 h | 664 | 128 | 0.953 | 0.897 | 0.981 | 0.047 |
| 24 h | 552 | 141 | 0.972 | 0.901 | 0.995 | 0.028 |

Skill **improves** with window length. This is a property of the label definition, not a
modelling triumph: a 24 h window contains more opportunities for an event, and the
simulator's hazard grows with window length, so the positive class becomes easier to
separate. In reality the opposite pressure exists — longer lead times are harder to
forecast — so the honest statement is: *per-window reporting is mandatory; an aggregate
recall would hide both effects.*

### 6.3 Location-wise risk

`models/location_risk.csv` aggregates mean predicted probability, observed flood rate and
alert rate per station, producing a ranked list suitable for a control room. The map in
the dashboard applies one common weather scenario to all stations while preserving each
site's terrain, isolating *terrain-driven* differences in risk — the project's "terrain
feature integration" contribution.

### 6.4 Explainability

Three independent methods:

1. **Native importance** — not available for the SVM winner; the pipeline falls back to
   permutation importance so the ranking is never empty.
2. **Permutation importance** (hold-out, AUC drop, measured) — rainfall intensity
   dominates by an order of magnitude (0.217 AUC drop); then soil moisture (0.025),
   cumulative rainfall (0.020), prediction window (0.009), land cover (0.006), river
   proximity (0.006) and antecedent history (0.005). Slope, elevation and the raw
   coordinates sit at 0.000 ± 0.002, i.e. indistinguishable from the noise floor —
   their influence is already carried by the engineered indices
   (`flashiness_index`, `concentration_time_hr`) and by each other.
3. **SHAP** — `TreeExplainer` for tree ensembles (exact) and `PermutationExplainer`
   (model-agnostic, bounded cost) for the SVM. Directionally consistent: high intensity
   with high soil moisture always pushes risk up; low antecedent moisture pushes it down.

Agreement across methods is the check that matters. Where they disagree, permutation
importance is trusted more because it measures predictive reliance on held-out data.

*(Figures 17–18; figure 16 is intentionally absent because the SVM has no native
`feature_importances_` — the fallback is permutation importance.)*

A caution that belongs next to these numbers: permutation importance is computed on
*simulated* data, so a near-zero rank means "the simulator made this feature
redundant", not "terrain does not matter for flash floods". Negative values
(`slope −0.0000`, `longitude −0.0003`, `humidity −0.0010`, `elevation −0.0016`) are
ordinary noise from shuffling a column the model barely relies on.

---

## 7. Discussion

**What decided performance?** In descending order: (1) the decision threshold, (2) the
antecedent-moisture features, (3) class-imbalance handling, (4) the algorithm. Teams that
report a single accuracy figure at threshold 0.5 are reporting the least informative
number in the table.

**Why keep a linear model in the comparison?** Because it is within noise of the winner
and is fully interpretable. For a public-warning system, a 0.3-point AUC difference rarely
justifies losing the ability to say "because soil moisture and rainfall intensity were
both extreme".

**Risk bands are a presentation layer.** Low (<35 %), Moderate (35–65 %), High (≥65 %) are
cut-points chosen for the dashboard. They are *not* classes the model was trained on, and
they should be calibrated with stakeholders against real cost ratios. The model's only
output is the binary label at the stored threshold.

**What would change the conclusions?** Real data. Everything above describes pipeline
behaviour under a known generative process. With real labels, the same protocol would
produce lower and noisier scores, and the terrain features might matter more (or less)
once real spatial heterogeneity replaces the simulator's station effects.

---

## 8. Limitations and threats to validity

1. **Simulated data** — the headline caveat; no real-world skill is demonstrated.
2. **Constructed labels** — thinning of event catalogues and reporting bias towards
   populated areas will affect real training.
3. **Station-level resolution** — 14 stations, not a grid; smooth spatial interpolation is
   assumed and unverified.
4. **Static terrain** — slope and elevation cannot explain event-to-event variation alone;
   they only modulate.
5. **No routing** — upstream water movement is not modelled; the system cannot represent a
   flood caused by a burst upstream of an otherwise dry location.
6. **No probability calibration** — probabilities come from the classifier (Platt scaling
   inside SVC, but no post-hoc isotonic calibration), so "70 %" should be read as a score,
   not a frequency.
7. **Window-dependence of the label** — comparing recall across windows is confounded by
   the different base rates.
8. **Threshold encodes a cost assumption** — F₂ is a reasonable choice for life-safety, but
   it is an assumption that stakeholders should ratify.
9. **Single split** — one 80/20 split with a fixed seed; repeated nested CV would tighten
   the confidence intervals.

---

## 9. Future work

1. **Real-data merge and retrain** (highest value; no code change required).
2. **Spatio-temporal validation** — leave-one-catchment-out and leave-one-year-out splits
   to test transferability rather than interpolation.
3. **Probability calibration** — isotonic regression or Platt scaling, with reliability
   diagrams and Brier score.
4. **Sequence models** — LSTM/TCN over half-hourly IMERG series for 1–3 h lead times,
   where the current feature set is weakest on precision (0.731 at 1 h).
5. **Cost-sensitive learning** — replace the F₂ threshold rule with an explicit cost
   matrix once the false-alarm cost is known from a pilot with a district control room.
6. **Operational integration** — scheduled ingestion of IMD/GPM nowcasts, SMS/IVR alerts,
   and a human-in-the-loop confirmation step.

---

## 10. Conclusion

This project delivers a complete, reproducible supervised-learning system for flash-flood
occurrence in hilly terrain: a documented data layer with an honest provenance statement,
a leakage-free feature and preprocessing pipeline, a seven-algorithm comparison with
cross-validated tuning, a recall-oriented decision policy, false-negative and lead-time
analyses, three-way explainability, and a Streamlit dashboard that separates the model's
binary output from its human-readable risk band.

On the development dataset the best model reaches recall 0.914, precision 0.882 and
ROC-AUC 0.964, missing 55 of 639 floods. The most transferable lesson is methodological:
under class imbalance and asymmetric error costs, **the decision threshold and the choice
of evaluation metric dominate the choice of algorithm** — and a linear model with
physically meaningful features remains a serious competitor to any black box.

The system is not yet a flood-warning service. It is a correctly built machine that is
ready to be pointed at real data, with all of its assumptions written down.

---

## References

1. Tellman, B. et al. (2021). Satellite imaging reveals increased proportion of population
   exposed to floods. *Nature* 596, 80–86.
2. Lundberg, S. M., & Lee, S.-I. (2017). A unified approach to interpreting model
   predictions. *NeurIPS*.
3. Breiman, L. (2001). Random Forests. *Machine Learning* 45, 5–32.
4. Chen, T., & Guestrin, C. (2016). XGBoost: A scalable tree boosting system. *KDD*.
5. Pedregosa, F. et al. (2011). Scikit-learn: Machine learning in Python. *JMLR* 12.
6. Pai, D. S. et al. (2014). Development of a new high spatial resolution (0.25° × 0.25°)
   long period daily gridded rainfall data set over India. *MAUSAM* 65.
7. Huffman, G. J. et al. (2020). Integrated Multi-satellite Retrievals for GPM (IMERG),
   Algorithm Theoretical Basis Document, NASA GSFC.
8. Dorigo, W. et al. (2017). ESA CCI Soil Moisture for improved Earth system
   understanding. *Remote Sensing of Environment* 203.
9. Farr, T. G. et al. (2007). The Shuttle Radar Topography Mission. *Reviews of
   Geophysics* 45.
10. Lehner, B., Verdin, K., & Jarvis, A. (2008). New global hydrography derived from
    spaceborne elevation data. *EOS Transactions* 89.
11. Buchhorn, M. et al. (2020). Copernicus Global Land Service: Land Cover 100 m.
12. Muñoz-Sabater, J. et al. (2021). ERA5-Land: a state-of-the-art global reanalysis
    dataset for land applications. *Earth System Science Data* 13.
13. Saito, T., & Rehmsmeier, M. (2015). The precision-recall plot is more informative than
    the ROC plot when evaluating binary classifiers on imbalanced datasets. *PLoS ONE* 10.

---

## Appendix A — Reproduction

```bash
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt

python scripts/build_dataset.py --rows-per-location 1200   # -> data/processed/*.csv
python scripts/run_eda.py                                  # -> reports/figures/01-09
python scripts/run_training.py                             # -> models/*, figures 10-18
python scripts/make_diagrams_and_deck.py                  # -> figures 19-20, .pptx
python scripts/build_notebook.py                           # -> notebooks/*.ipynb
streamlit run app/streamlit_app.py                         # dashboard
```

Seeds: `random_state = 42` for the split, the folds, every estimator and permutation
importance. Environment recorded in `models/metrics.json` (`sklearn_version`, timestamps).

## Appendix B — Artefact index

| Artefact | Path |
|---|---|
| Trained pipeline + threshold | `models/flood_risk_pipeline.joblib` |
| All metrics, CV, lead time, FN, importance | `models/metrics.json` |
| Comparison table | `models/model_comparison.csv` |
| Grid-search trials | `models/cv_results.csv` |
| False-negative analyses | `models/false_negative*.csv` |
| Location risk | `models/location_risk.csv` |
| Feature importance (all methods) | `models/feature_importance.csv` |
| Figures | `reports/figures/01…20` |
| Slide deck | `reports/presentation/Flash_Flood_Risk_Presentation.pptx` |

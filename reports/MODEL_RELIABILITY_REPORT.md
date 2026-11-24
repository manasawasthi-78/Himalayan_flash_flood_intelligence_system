# Model Reliability Report

> **Simulated-data notice.** Every number below is computed on the
> physics-informed SIMULATED dataset (`is_synthetic = 1`). It characterises how
> the pipeline behaves and how trustworthy its probabilities are *as measured on
> this data*. It is not evidence of real-world flood-prediction skill.

## 1. Question

The Phase 3 suite found one defect (non-monotonic rainfall response) and two
warnings. This report decides what, if anything, should replace the shipped
SVM-RBF — and whether the project is ready for real-data integration.

## 2. Candidates evaluated

| Candidate | Why it is in the comparison |
|---|---|
| SVM-RBF, Platt (as shipped) | the incumbent; reference point |
| SVM-RBF + sigmoid calibration | keeps the incumbent, fixes the probability scale |
| SVM-RBF + isotonic calibration | strongest calibration for large samples |
| Random Forest | different bias/variance profile, probability averaging |
| Gradient Boosting | strongest tabular baseline in the original comparison |
| Hist-GB + monotone constraints | guarantees the physical shape rather than hoping for it |

## 3. Leakage-free comparison (3-fold outer CV)

| model_label | recall | precision | f1 | roc_auc | pr_auc | false_negative_rate | brier | ece |
|---|---|---|---|---|---|---|---|---|
| Gradient Boosting | 0.9224 | 0.8305 | 0.8738 | 0.9610 | 0.9333 | 0.0776 | 0.0314 | 0.0097 |
| Hist-GB (monotone) + isotonic | 0.9208 | 0.8322 | 0.8742 | 0.9624 | 0.9270 | 0.0792 | 0.0307 | 0.0047 |
| Hist-GB + monotone constraints | 0.9196 | 0.8359 | 0.8756 | 0.9617 | 0.9384 | 0.0804 | 0.0315 | 0.0144 |
| Random Forest | 0.9077 | 0.8182 | 0.8605 | 0.9609 | 0.9287 | 0.0923 | 0.0384 | 0.0281 |
| SVM-RBF + isotonic calibration | 0.9252 | 0.8389 | 0.8798 | 0.9619 | 0.9275 | 0.0748 | 0.0289 | 0.0057 |
| SVM-RBF (Platt, as shipped) | 0.9249 | 0.8405 | 0.8806 | 0.9628 | 0.9373 | 0.0751 | 0.0297 | 0.0104 |
| SVM-RBF + sigmoid calibration | 0.9246 | 0.8433 | 0.8820 | 0.9628 | 0.9373 | 0.0754 | 0.0301 | 0.0139 |

## 4. Monotonicity audit

Six fixed-weather scenarios, intensity swept 0–90 mm/hr, every other feature held
constant. `scenarios_with_falling_probability` counts curves where the score
declines somewhere after its peak.

| model | model_label | scenarios_tested | scenarios_with_falling_probability | max_drop_after_peak | mean_spearman | min_spearman |
|---|---|---|---|---|---|---|
| gradient_boosting | Gradient Boosting | 6 | 6 | 0.0989 | 0.6919 | 0.6083 |
| hgb_monotone | Hist-GB + monotone constraints | 6 | 0 | 0.0000 | 0.7366 | 0.6461 |
| random_forest | Random Forest | 6 | 6 | 0.0036 | 0.6303 | 0.4020 |
| svm_platt | SVM-RBF (Platt, as shipped) | 6 | 6 | 0.4552 | -0.5456 | -0.7434 |

![monotonicity](figures/26_monotonicity_check.png)

![response](figures/22_rainfall_response_curves.png)

## 5. Are monotone constraints scientifically justified?

For the feature set used here: **yes, for a well-defined subset, and no for the
rest.** Flood probability should be non-decreasing in every term that adds water
or speeds its concentration, and non-increasing in distance to the channel:

| Direction | Features | Justification |
|---|---|---|
| +1 | rainfall_intensity, cumulative_rainfall, prev_rainfall_history | more water cannot lower flood probability, all else equal |
| +1 | soil_moisture, antecedent_wetness | wetter soil → less infiltration, more runoff |
| +1 | slope_deg, flashiness_index | steeper slope → shorter time of concentration |
| +1 | drainage_density | denser channel network → faster concentration |
| +1 | humidity_pct | near-saturated air sustains convective cells; proxy for wet regime |
| +1 | prediction_window_hr | a longer window is easier to satisfy (by definition of the label) |
| +1 | runoff_index, saturation_pressure | products of the above, so the sign is inherited |
| −1 | river_proximity_m, concentration_time_hr | farther from / slower to the channel → lower peak |
| 0 | elevation, temperature, latitude, longitude, month_sin/cos | no defensible global sign (orographic and seasonal effects are non-monotone); the simulator itself gives elevation no direct hazard role |

Empirically the constrained learner is monotone in **6 of 6** scenarios and loses only 0.0011 ROC-AUC versus the unconstrained incumbent — a small price for a guaranteed shape.

The constraint is a **scientific assumption, not a statistical finding**: it says
"we refuse to learn a physically impossible response even if the sample suggests
one". That is the correct trade for a safety system, and it must be stated as an
assumption in the report.

## 6. Selection

Weights: recall 0.30 (missed floods are the expensive error), ROC-AUC 0.15,
PR-AUC 0.10, calibration 0.20, monotonicity 0.15, speed 0.10.

| model | recall | precision | f1 | roc_auc | pr_auc | false_negative_rate | brier | ece | monotone_share | selection_score |
|---|---|---|---|---|---|---|---|---|---|---|
| hgb_isotonic | 0.9208 | 0.8322 | 0.8742 | 0.9624 | 0.9270 | 0.0792 | 0.0307 | 0.0047 | 1.0000 | 0.7734 |
| hgb_monotone | 0.9196 | 0.8359 | 0.8756 | 0.9617 | 0.9384 | 0.0804 | 0.0315 | 0.0144 | 1.0000 | 0.7699 |
| svm_isotonic | 0.9252 | 0.8389 | 0.8798 | 0.9619 | 0.9275 | 0.0748 | 0.0289 | 0.0057 | 0.0000 | 0.6541 |
| svm_platt | 0.9249 | 0.8405 | 0.8806 | 0.9628 | 0.9373 | 0.0751 | 0.0297 | 0.0104 | 0.0000 | 0.6509 |
| svm_sigmoid | 0.9246 | 0.8433 | 0.8820 | 0.9628 | 0.9373 | 0.0754 | 0.0301 | 0.0139 | 0.0000 | 0.6488 |
| gradient_boosting | 0.9224 | 0.8305 | 0.8738 | 0.9610 | 0.9333 | 0.0776 | 0.0314 | 0.0097 | 0.0000 | 0.6207 |
| random_forest | 0.9077 | 0.8182 | 0.8605 | 0.9609 | 0.9287 | 0.0923 | 0.0384 | 0.0281 | 0.0000 | 0.5793 |

**Recommended: `hgb_isotonic` (Hist-GB (monotone) + isotonic).**

- recall 0.921, PR-AUC 0.927, false-negative rate 0.079
- Brier 0.0307, ECE 0.005
- monotone in 100% of tested scenarios

**Why this and not the best-scoring SVM.** `svm_isotonic` has marginally better
recall (0.925 vs 0.921, i.e. a handful of missed floods per 1,600 test rows) and a
lower Brier score, but it keeps the incumbent's inverted rainfall response: in the
wet-steep-urban scenario its probability falls by up to 0.46 between its peak and
90 mm/hr. For an early-warning product that is a safety defect, not a metric trade —
the model would de-escalate exactly when the storm is worst. The monotone Hist-GB
gives up a little PR-AUC and recall to remove that failure mode, and its isotonic
layer then makes it the best-calibrated candidate here (ECE 0.005).

### What was deliberately NOT done

* `models/flood_risk_pipeline.joblib` and `models/metrics.json` were **not**
  overwritten — the shipped numbers stay reproducible and comparable.
* No model was promoted automatically. The recommendation above is a document;
  switching the dashboard to it is a separate, explicit decision.
* The isotonic layer sits on top of a **monotone** learner, so it only re-scales a
  curve that already has the right shape; it is not being used to rescue a
  non-monotone score. Even so, an isotonic step function fitted on ~2.7 k rows per
  fold is the least stable component here: re-fit it on real data before trusting
  absolute probabilities, and fall back to sigmoid if the real calibration set is
  small.

## 7. Ready for real-world data integration?

**Yes for the pipeline, no for the deployment.** Concretely:

| Aspect | Status |
|---|---|
| Code path, schema, split logic, calibration harness | ready; nothing to rewrite for a real CSV |
| Probability quality | fixable and now measured; a constrained/calibrated learner is available |
| Real-world skill | **unknown** — every number here comes from a simulator |
| Tail behaviour on real rainfall | untested; the simulator's tail is thinner than a monsoon cloudburst |
| Label noise from GFD/DFO | not yet quantified; expect it to dominate the error budget |

The recommendation is therefore: **merge the real datasets, retrain, and re-run
this exact study** (it is one command). Choose between the calibrated SVM and the
monotone Hist-GB on *that* evidence, with the safety weighting above. Do not ship
either on simulated-only evidence.
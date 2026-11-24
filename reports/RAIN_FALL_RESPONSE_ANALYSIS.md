# Rainfall Response Analysis

> **Simulated-data notice.** Every number below is computed on the
> physics-informed SIMULATED dataset (`is_synthetic = 1`). It characterises how
> the pipeline behaves and how trustworthy its probabilities are *as measured on
> this data*. It is not evidence of real-world flood-prediction skill.

## 1. The finding that triggered this study

Phase 3 functional testing showed the shipped SVM-RBF returns **lower**
probability at high rainfall than at moderate rainfall, with every other input
held fixed. Measured on the shipped bundle:

| intensity (mm/hr) | 0 | 8 | 20 | 45 | 75 |
|---|---|---|---|---|---|
| P(flood) | 0.002 | 0.010 | 0.993 | 0.648 | 0.545 |

A warning system that says "75 mm/hr is safer than 20 mm/hr" is unsafe to
deploy, whatever its AUC.

## 2. Is the non-monotonicity in the data? No.

`src/floodrisk/data_generation.py` builds a latent hazard index and thresholds it:

```python
wetness_term = 0.060 * cumulative + 0.75 * intensity + 0.025 * prev_history
hazard = wetness_term * (0.35 + 0.65*saturation) * (0.55 + 0.50*runoff_coeff)
                   * (0.65 + 0.55*terrain) * (0.60 + 0.50*proximity)
                   * (0.80 + 0.50*log2(window)/log2(24)) * hazard_mult + noise
label = hazard > 82nd percentile  (then 1.5% of labels flipped)
```

* every coefficient on rainfall, cumulative rainfall and antecedent history is
  **positive**, and every multiplier is a positive affine term of a positively-
  bounded quantity — so the hazard is monotone non-decreasing in rainfall by
  construction;
* rainfall also drives cumulative rainfall in the same row
  (`cumulative = intensity × duration × U(0.6, 1.1)`), which reinforces the
  monotone direction rather than reversing it.

Recomputed from the generator's own formula, the latent hazard has **AUC 0.9639** against the released labels (below 1.0 only because of
the injected 1.5 % label flips and the unobserved noise term). That is the ceiling
any model can reach on this data, and the shipped SVM reaches 0.9637 — so the model is not losing discrimination; it is losing
**shape**.

## 3. What the data actually shows

- flood rate rises monotonically across intensity bins (0.984 at 15–30 mm/hr → 1.000 at 30–45 → 1.000 above 45);
- Spearman(intensity, label) = 0.594;
- density collapses in the tail: only 0.03% of
  rows exceed 45 mm/hr and 0.00% exceed 60.

| class | n | rain_mean | rain_median | rain_p90 | rain_max |
|---|---|---|---|---|---|
| no flood | 13604 | 2.6060 | 1.8900 | 6.0500 | 29.4000 |
| flood | 3196 | 11.2200 | 10.1800 | 18.3550 | 52.0100 |

### Flood rate by intensity bin

| bucket | n | flood_rate | mean_soil |
|---|---|---|---|
| [0, 2) | 7123 | 0.0161 | 20.6480 |
| [2, 5) | 4542 | 0.0357 | 25.8752 |
| [5, 10) | 3334 | 0.3800 | 28.4173 |
| [10, 15) | 1134 | 0.8774 | 30.5600 |
| [15, 20) | 442 | 0.9819 | 31.8610 |
| [20, 30) | 183 | 0.9891 | 34.3609 |
| [30, 45) | 37 | 1.0000 | 35.8429 |
| [45, 60) | 5 | 1.0000 | 37.3200 |

![class conditional rainfall](figures/25_class_conditional_rainfall.png)

## 4. Why the SVM bends downward anyway

Three mechanisms, in order of importance:

1. **Sparse tail + RBF locality.** Above ~40 mm/hr there are a few hundred rows.
   An RBF kernel with `gamma='scale'` fits islands around training points; between
   islands the decision value can fall even though the data is monotone.
2. **Platt scaling on an extreme margin.** `SVC(probability=True)` fits a sigmoid to
   5-fold internal decision values. In the far tail the decision value sits outside
   the range the sigmoid was fitted on, so probabilities are compressed toward 0.5
   — which is exactly where the curve flattens to ~0.55.
3. **Feature scaling.** `StandardScaler` turns 75 mm/hr into a >6σ value; distance
   to the nearest support vector stops changing smoothly out there.

## 5. Response curves, six fixed-weather scenarios

Each panel holds every feature constant (soil, slope, cover, window, terrain,
location) and sweeps intensity from 0 to 90 mm/hr.

![response curves](figures/22_rainfall_response_curves.png)

| scenario | model | spearman | n_falls | peak_intensity | p_at_20 | p_at_75 | is_monotone |
|---|---|---|---|---|---|---|---|
| Cherrapunji-like, very wet | gradient_boosting | 0.7379 | 2 | 21.0000 | 0.9994 | 0.9995 | False |
| Cherrapunji-like, very wet | hgb_monotone | 0.7381 | 0 | 21.0000 | 0.9996 | 0.9997 | True |
| Cherrapunji-like, very wet | random_forest | 0.7377 | 3 | 21.0000 | 0.9842 | 0.9876 | False |
| Cherrapunji-like, very wet | svm_platt | -0.6799 | 73 | 13.0000 | 0.9929 | 0.5484 | False |
| dry forest, gentle slope | gradient_boosting | 0.7695 | 7 | 34.0000 | 0.6371 | 0.7370 | False |
| dry forest, gentle slope | hgb_monotone | 0.9131 | 0 | 41.0000 | 0.8127 | 0.9411 | True |
| dry forest, gentle slope | random_forest | 0.6105 | 10 | 37.0000 | 0.5878 | 0.7014 | False |
| dry forest, gentle slope | svm_platt | 0.0172 | 68 | 25.0000 | 0.6060 | 0.5450 | False |
| moderate agriculture | gradient_boosting | 0.6950 | 3 | 18.0000 | 0.9979 | 0.9979 | False |
| moderate agriculture | hgb_monotone | 0.7380 | 0 | 21.0000 | 0.9983 | 0.9987 | True |
| moderate agriculture | random_forest | 0.6842 | 5 | 17.0000 | 0.9873 | 0.9873 | False |
| moderate agriculture | svm_platt | -0.5105 | 73 | 15.0000 | 1.0000 | 0.5451 | False |
| moderate, 24 h window | gradient_boosting | 0.6952 | 3 | 18.0000 | 0.9991 | 0.9991 | False |
| moderate, 24 h window | hgb_monotone | 0.7380 | 0 | 21.0000 | 0.9992 | 0.9994 | True |
| moderate, 24 h window | random_forest | 0.6842 | 5 | 17.0000 | 0.9873 | 0.9873 | False |
| moderate, 24 h window | svm_platt | -0.6144 | 70 | 14.0000 | 1.0000 | 0.5451 | False |
| wet steep urban | gradient_boosting | 0.6083 | 2 | 13.0000 | 0.9997 | 0.9997 | False |
| wet steep urban | hgb_monotone | 0.6461 | 0 | 15.0000 | 0.9997 | 0.9997 | True |
| wet steep urban | random_forest | 0.6632 | 3 | 16.0000 | 0.9886 | 0.9886 | False |
| wet steep urban | svm_platt | -0.7434 | 56 | 10.0000 | 0.8351 | 0.5448 | False |
| wet steep urban, 1 h window | gradient_boosting | 0.6456 | 2 | 15.0000 | 0.9963 | 0.9963 | False |
| wet steep urban, 1 h window | hgb_monotone | 0.6461 | 0 | 15.0000 | 0.9972 | 0.9972 | True |
| wet steep urban, 1 h window | random_forest | 0.4020 | 4 | 16.0000 | 0.9641 | 0.9645 | False |
| wet steep urban, 1 h window | svm_platt | -0.7424 | 57 | 10.0000 | 0.8122 | 0.5448 | False |

## 6. Conclusion

The dataset is monotone; the SVM is not. The defect is a **model/calibration**
defect, and it is fixable without inventing data: calibrate the probabilities
properly (isotonic), and/or use a learner that can be constrained to be monotone
in the physically monotone features (see `reports/CALIBRATION_REPORT.md`).
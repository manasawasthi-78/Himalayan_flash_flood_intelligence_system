# Calibration Report

> **Simulated-data notice.** Every number below is computed on the
> physics-informed SIMULATED dataset (`is_synthetic = 1`). It characterises how
> the pipeline behaves and how trustworthy its probabilities are *as measured on
> this data*. It is not evidence of real-world flood-prediction skill.

## 1. Why calibration is the right lens

The shipped SVM is accurate in *ranking* (ROC-AUC 0.9637) but its probabilities are not trustworthy out of the box:
Platt scaling is fitted on internal cross-validation of the training set, and in
the sparse rainfall tail it compresses toward 0.5. Calibration answers "when the
model says 70 %, how often is it right?" — the only question a control room cares
about.

## 2. Protocol (leakage-free)

```text
for each of 3 outer stratified folds:
    split the training part into fit (80%) / calibrate (20%)
    fit the base learner on 'fit'
    fit the calibrator (prefit mode) on 'calibrate'
    tune the F2 threshold on 'calibrate'
    score once on the untouched outer test fold
```

No test fold informs fitting, calibration or threshold selection, and no fold
shares rows with another. Brier/ECE are computed on pooled out-of-fold predictions.

## 3. Results (mean over 3 folds)

| model_label | recall | precision | f1 | roc_auc | pr_auc | false_negative_rate | brier | ece | threshold |
|---|---|---|---|---|---|---|---|---|---|
| Gradient Boosting | 0.9224 | 0.8305 | 0.8738 | 0.9610 | 0.9333 | 0.0776 | 0.0314 | 0.0097 | 0.2200 |
| Hist-GB (monotone) + isotonic | 0.9208 | 0.8322 | 0.8742 | 0.9624 | 0.9270 | 0.0792 | 0.0307 | 0.0047 | 0.1567 |
| Hist-GB + monotone constraints | 0.9196 | 0.8359 | 0.8756 | 0.9617 | 0.9384 | 0.0804 | 0.0315 | 0.0144 | 0.2667 |
| Random Forest | 0.9077 | 0.8182 | 0.8605 | 0.9609 | 0.9287 | 0.0923 | 0.0384 | 0.0281 | 0.3333 |
| SVM-RBF + isotonic calibration | 0.9252 | 0.8389 | 0.8798 | 0.9619 | 0.9275 | 0.0748 | 0.0289 | 0.0057 | 0.1233 |
| SVM-RBF (Platt, as shipped) | 0.9249 | 0.8405 | 0.8806 | 0.9628 | 0.9373 | 0.0751 | 0.0297 | 0.0104 | 0.2367 |
| SVM-RBF + sigmoid calibration | 0.9246 | 0.8433 | 0.8820 | 0.9628 | 0.9373 | 0.0754 | 0.0301 | 0.0139 | 0.2400 |

![reliability](figures/23_reliability_diagram.png)

![brier](figures/27_brier_comparison.png)

## 4. What the numbers say

- **Discrimination is essentially unchanged** by calibration: ROC-AUC 0.9628 (as shipped) vs 0.9619 (isotonic) — as theory predicts, a monotone transform cannot change the ranking.
- **Probability quality improves substantially**: Brier 0.0297 → 0.0289 and ECE 0.010 → 0.006 with isotonic.
- **Recall at the tuned F2 threshold**: as shipped 0.925, isotonic 0.925, monotone Hist-GB 0.920.
- Isotonic maps are step functions fitted on ~2.7 k rows per fold; they are the
  best calibrated here but can overfit with smaller calibration sets. Sigmoid is
  the safer default when calibration data is scarce.

## 5. Caveat

Perfect calibration on simulated data means "consistent with this generator", not
"correct in the field". Real rainfall has distribution shift the simulator cannot
reproduce, so recalibrate on real data before any operational use.
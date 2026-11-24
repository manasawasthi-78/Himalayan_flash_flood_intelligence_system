# Train/Test Strategy — Real Data

Generated 2026-11-23 22:27 UTC. Existing split JSON files are **configurations only**.

## Current configurations

- multi_event_splits.json defines leave-one-event-out for two DFO events and leave-one-location-out for 528 cells.
- flood_risk_real_splits.json defines spatial and temporal schemes for a single 2007 pilot.
- Neither file contains a real-data fitted model or evaluation.
- Stored model metrics are synthetic.

## Decision

**Do not train a real-data classifier yet.** Current data lack verified dry controls, event-time labels, and enough independently adjudicated events. HP_2005_07_DFO2689 remains caveated; HP_2023_07_SAR and HP_2023_08_SAR remain Probable.

## Protocol once data pass readiness

1. Freeze event registry and label protocol before fitting.
2. Define forecast issue time; predictors must precede the target window.
3. Outer leave-one-event-out validation; report each held-out event separately.
4. Inner buffered spatial group folds by cell/block, using training events only.
5. Fit imputers, transforms, class weighting, and encoding on each training fold only.
6. Choose thresholds on training-fold out-of-fold predictions, never on the held-out event.
7. Report precision, recall, F1, PR-AUC, ROC-AUC, false-negative rate, Brier score, calibration, confusion matrix, per-event uncertainty and error analysis.

| Gate | State |
|---|---|
| Independent events | Two DFO records; one caveated. Insufficient for robust generalization. |
| Repeated cells | 528 cells repeat; spatial grouping/buffer required. |
| Temporal separation | Event-window labels may overlap daily predictors; issue-time alignment unresolved. |
| Verified controls | Not available at required standard. |
| Real-data metrics | None. |


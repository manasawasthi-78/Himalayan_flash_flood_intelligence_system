# Real-Data Model Report

Generated 2026-11-24. **No real-data model was trained.**

## Decision

The Phase 4.7 gate is **NO-GO**. Do not report the existing model as a real-data flood predictor. Processed real event datasets are used for historical mapping and evidence investigation only.

## Readiness evidence

- The GFD/DFO table contains two event records on 528 repeated grid cells. HP_2005_07_DFO2689 is caveated and has a broad multi-country composite; HP_2007_08_DFO156 is a multi-day composite.
- Numeric zero labels include outside-window, raw-only, or no-detection rows. These are not verified dry observations.
- The two 2023 Sentinel-1 event verdicts remain Probable; there is no second independent extent product.
- Daily meteorology is not aligned to a defensible issue-time / target-lead protocol.
- The saved split JSON files are plans, not fitted-model evaluations.

## Metrics

Real-data precision, recall, F1, ROC-AUC, PR-AUC, Brier score, calibration and confusion matrix: **not available** because no real model was fit. The existing `models/metrics.json` is marked synthetic and must be discussed separately.

## Next data gate

Adjudicate additional independent events, define observed dry controls and valid-observation masks, freeze a label protocol, align predictors before an explicit forecast issue time, and complete buffered event-held-out validation before training.

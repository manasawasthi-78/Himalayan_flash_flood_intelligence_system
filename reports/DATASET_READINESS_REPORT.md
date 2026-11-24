# Phase 4.7 — Dataset Readiness Report

Generated 2026-11-23 22:27 UTC by scripts/audit_phase47_readiness.py. Read-only audit; no model was fitted.

## Decision

**Real-data model training gate: NO-GO.** Current data support historical evidence mapping and pipeline research, but not a defensible binary flood forecast model. No model, metric, artifact, dataset, or prior report was changed by the audit.

## Inventory and integrity

| Dataset | Rows | Columns | Cells | Duplicate event-cell-date keys |
|---|---:|---:|---:|---:|
| multi_event_dataset.csv | 35,376 | 38 | 528 | 0 |
| third_event_dataset.csv | 15,840 | 26 | 528 | 0 |
| flood_risk_real.csv | 8,448 | 42 | 528 | 0 |

Nulls across the 12 required label/feature fields audited in the GFD table: **0**. Complete fields do not mean observed dry ground truth.

## DFO/GFD event inventory

| Event | Rows | Cells | Observation span | Verified-positive rows | Raw-positive rows | Outside-window rows | Raw-only rows | No-detection rows |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| HP_2005_07_DFO2689 | 26,928 | 528 | 2005-06-30–2005-08-19 | 861 | 6,109 | 0 | 0 | 0 |
| HP_2007_08_DFO156 | 8,448 | 528 | 2007-08-07–2007-08-22 | 120 | 834 | 0 | 0 | 0 |

HP_2005_07_DFO2689 is a secondary, caveated 41-day multi-country composite whose centroid is outside Himachal; it overlaps documented Himachal flood reports but does not provide Himachal-specific cell-day labels. HP_2007_08_DFO156 has a six-day flood-extent composite; it does not identify onset time at daily precision.

## Sentinel-1 event evidence

| Event | Confirmed-class cells | Probable cells | Uncertain cells | Rejected cells | Event-level verdict |
|---|---:|---:|---:|---:|---|
| HP_2023_07_SAR | 1 | 7 | 22 | 498 | Probable |
| HP_2023_08_SAR | 0 | 10 | 25 | 493 | Probable |

These are cell-event classes; both 2023 event-level verdicts remain Probable. Rejected means rejected by the project detector rule, not confirmed dry. Uncertain remains unlabeled.

## Findings

- **Labels:** GFD verified positives are sparse and rule-derived, with known spatial-resolution, cloud, snow/ice, and composite-window limitations.
- **Negatives:** status fields include outside_event_window, raw_only, and no_detection. Some have numeric zero labels; they cannot be called verified dry observations.
- **Repeated cells:** 528 cells repeat across the two DFO event records. Random row splitting would mix spatially correlated rows.
- **Temporal leakage risk:** daily meteorology can overlap the multi-day extent window. Forecast issue time and target lead time are not established for this supervised label.
- **Validation:** split JSON files are configurations, not real-data evaluation results.
- **Missing independent evidence:** the two 2023 SAR events remain Probable; the 2005 GFD label remains caveated.

## Gate requirements

Before fitting: exact issue-time/lead-time labels; valid-observation masks; independently verified dry controls; more independently adjudicated events; event-held-out plus buffered spatial validation; fold-only preprocessing and threshold selection; per-event calibration and error analysis.

Evidence checked: processed datasets and metadata/split JSON; multi_event_registry.json; PHASE_4_6_FINAL_AUDIT.md; THIRD_EVENT_VALIDATION.md; DATA_QUALITY_REPORT.md; LABEL_QUALITY_REPORT.md; models/metrics.json.

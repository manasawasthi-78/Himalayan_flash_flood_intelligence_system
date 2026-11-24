# Negative Sample Audit

Generated 2026-11-23 22:27 UTC. No verified dry/control set is established. Missing detections are not automatically negatives.

## GFD/DFO status counts

| label_status | Rows | Interpretation |
|---|---:|---|
| no_flood_detected_in_event_window | 17,873 | Review before use. |
| outside_event_window_no_catalogued_flood | 10,560 | Review before use. |
| unverified_water_detection | 5,962 | Review before use. |
| verified_flood | 981 | Review before use. |

## One-event real-data pilot

flood_risk_real.csv contains only GFD/DFO 3164 for August 2007 on 528 cells. Status counts: {"flood_detected_in_gfd_extent": 834, "no_flood_detected_in_event_window": 2334, "outside_event_window_no_catalogued_flood": 5280}. The 120 plausible-flood rows are rule-screened positives, not a sufficient labelled training set. no_flood_detected remains detector-specific; outside_window is not a negative; implausible_high_elevation_water is rejected evidence, not dry ground.

## 2023 SAR classes

Across 1,056 cell-event pairs, the Phase 4.6 audit reports 1 Confirmed-class, 17 Probable, 47 Uncertain, and 991 Rejected. Both event-level verdicts remain Probable. Rejected and Uncertain are not negative labels.

## Safe policy

Use a control only when sensor coverage is valid on the relevant dates, independent evidence supports no flood, and the target time window is explicit. Preserve confidence, masks, valid-pixel fraction, source, and date. Do not sample outside-window, masked, raw-only, uncertain, or rejected rows as verified dry. If that leaves too few controls, do not fit a binary classifier.

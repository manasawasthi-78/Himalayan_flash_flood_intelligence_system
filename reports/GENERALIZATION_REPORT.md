# Generalization Report

## Real-world generalization

Not measured. No real-data model was fitted, so the project has no event-held-out real-data score or estimate of transfer to a future Himachal flood.

## Risks identified

- Two GFD/DFO event records are too few for a robust event-held-out estimate; one is caveated.
- The same 528 grid cells repeat across the two records. Random row splits can leak location-specific structure.
- Labels aggregate event extents over multiple days while meteorology is daily; forecast issue time and lead time are not frozen.
- Missing or rejected detections are not verified dry controls.
- The two 2023 SAR events remain Probable, without independent second-extent confirmation.

## Appropriate future validation

Use outer leave-one-event-out evaluation with multiple independently adjudicated events, buffered spatial blocks inside training events, training-fold-only transformations and thresholds, and per-event confidence intervals. Do not tune on the held-out event. Report calibration and false negatives as well as discrimination.

The existing synthetic benchmark validation is not evidence of geographic or temporal generalization.

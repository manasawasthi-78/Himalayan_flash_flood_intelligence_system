# Error Analysis

## Real-data errors

Unavailable. There is no real-data model and no real-data confusion matrix. The project must not characterize label disagreements as model false positives or false negatives.

## Data/evidence errors to resolve

1. Preserve GFD statuses separately: verified positives, raw-only evidence, no detection, outside event window, and missing.
2. Keep SAR cell confidence levels Confirmed, Probable, Uncertain, Rejected; event-level verdict remains Probable for each 2023 record.
3. Audit spatial registration, valid-pixel masks, cloud/snow effects in GFD, and terrain layover/shadow constraints in SAR.
4. Separate event-date evidence from meteorological context; do not infer daily SAR label changes from repeated event-level classes.

## Synthetic artifact

Existing false-negative and calibration artifacts belong to the simulated benchmark pipeline. They may be used to inspect software behavior, but not to claim error rates on Himachal events. Keep them labelled synthetic in future presentations.

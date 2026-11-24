# Feature Leakage Audit

Generated 2026-11-23 22:27 UTC. **Outcome: WARN; real-data training is blocked.**

## Existing software path

The shipped predictor uses the allow-listed schema in src/floodrisk/config.py. Its stateless feature engineering and imputation/scaling/encoding pipeline are fitted inside scikit-learn model pipelines. ID and label columns are not part of the declared predictor list. This supports a no-direct-target-column finding for the existing synthetic pipeline; it is not a completed audit of a real-data training adapter because none was fitted.

## Unresolved real-data leakage and validation risks

| Risk | Evidence | Required control |
|---|---|---|
| Spatial reuse | 528 same grid cells repeat across both DFO events and across dates. | Group by cell; add spatial buffers. |
| Event reuse | Two GFD event records; 2005 is a caveated 41-day multi-country composite. | Hold out entire events; acquire more independent events. |
| Target-time overlap | Multi-day flood composites are aligned with daily rainfall without a proven forecast issue time. | Lag all predictors to the forecast issue time; exclude post-onset and target-window data. |
| Negative-label contamination | Numeric zeros include outside-window, raw-only, and no-detection statuses. | Keep these rows unlabeled unless verified as dry under adequate coverage. |
| Spatial prior | Latitude, longitude, static terrain and repeated cells can let random splits memorize location. | Buffered spatial folds nested in event-held-out evaluation. |
| SAR/GFD mismatch | SAR confidence remains a separate evidence label; no second extent product confirms event verdicts. | Do not merge into a binary target. |

## Metric provenance

models/metrics.json has is_synthetic=True, 16,800 rows, 13,440 train and 3,360 test rows; generated 2026-11-15T14:27:22. These are simulated benchmark metrics, not real-data skill.

## Finding

**No real-data model was trained.** Existing pipeline hygiene does not resolve temporal target leakage, uncertain negatives, or event scarcity.

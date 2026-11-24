"""Read-only Phase 4.7 dataset-readiness audit. Creates four new reports; never fits a model."""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
TARGETS = ["DATASET_READINESS_REPORT.md","FEATURE_LEAKAGE_AUDIT.md",
           "NEGATIVE_SAMPLE_AUDIT.md","TRAIN_TEST_STRATEGY.md"]
existing = [n for n in TARGETS if (REPORTS / n).exists()]
if existing:
    raise FileExistsError(f"Refusing to overwrite existing reports: {existing}")
multi = pd.read_csv(ROOT / "data/processed/multi_event_dataset.csv", low_memory=False)
sar = pd.read_csv(ROOT / "data/processed/third_event_dataset.csv", low_memory=False)
pilot = pd.read_csv(ROOT / "data/processed/flood_risk_real.csv", low_memory=False)
summary = json.loads((ROOT / "data/processed/multi_event_summary.json").read_text(encoding="utf-8"))
splits = json.loads((ROOT / "data/processed/multi_event_splits.json").read_text(encoding="utf-8"))
metrics = json.loads((ROOT / "models/metrics.json").read_text(encoding="utf-8"))
registry = json.loads((ROOT / "data/raw/real/multi_event_registry.json").read_text(encoding="utf-8"))
third_meta = json.loads((ROOT / "data/processed/third_event_meta.json").read_text(encoding="utf-8"))
model_ds = metrics.get("dataset", {})
now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
multi_key = ["event_id","location_id","observation_date"]
multi_dup = int(multi.duplicated(multi_key).sum())
sar_dup = int(sar.duplicated(multi_key).sum())
pilot_dup = int(pilot.duplicated(["event_id","cell_id","observation_date"]).sum())
multi_status = multi.label_status.fillna("MISSING").value_counts().to_dict()
pilot_status = pilot.label_status.fillna("MISSING").value_counts().to_dict()
cells = sar.drop_duplicates(["event_id","location_id"])
sar_classes = cells.groupby(["event_id","sar_label_confidence"]).size().unstack(fill_value=0)
shared = set.intersection(*(set(g.location_id) for _,g in multi.groupby("event_id")))
required = ["event_id","location_id","observation_date","latitude","longitude","elevation",
            "cumulative_rainfall","river_distance","raw_flood_label","verified_flood_label",
            "label_confidence","label_status"]
nulls = sum(int(multi[c].isna().sum()) for c in required if c in multi)
ev_rows = []
for e,g in multi.groupby("event_id",sort=True):
    s=g.label_status.fillna("MISSING").value_counts().to_dict()
    ev_rows.append((e,len(g),g.location_id.nunique(),g.observation_date.min(),g.observation_date.max(),
      int((g.verified_flood_label==1).sum()),int((g.raw_flood_label==1).sum()),
      s.get("outside_event_window",0),s.get("raw_only",0),s.get("no_detection",0)))
ev_table="\n".join(f"| {e} | {r:,} | {c:,} | {a}–{b} | {v:,} | {raw:,} | {out:,} | {ro:,} | {nd:,} |"
 for e,r,c,a,b,v,raw,out,ro,nd in ev_rows)
sar_table="\n".join("| "+e+" | "+" | ".join(str(int(sar_classes.loc[e].get(k,0))) for k in ["Confirmed","Probable","Uncertain","Rejected"])+" | Probable |" for e in sorted(sar_classes.index))
now_model=metrics.get("generated_at","unknown")
dsnote="No real-data model was trained. models/metrics.json is explicitly marked synthetic."
event_records = {e["event_id"]: e for e in registry.get("events",[])}
audit=f"""# Phase 4.7 — Dataset Readiness Report

Generated {now} by scripts/audit_phase47_readiness.py. Read-only audit; no model was fitted.

## Decision

**Real-data model training gate: NO-GO.** Current data support historical evidence mapping and pipeline research, but not a defensible binary flood forecast model. No model, metric, artifact, dataset, or prior report was changed by the audit.

## Inventory and integrity

| Dataset | Rows | Columns | Cells | Duplicate event-cell-date keys |
|---|---:|---:|---:|---:|
| multi_event_dataset.csv | {len(multi):,} | {multi.shape[1]} | {multi.location_id.nunique():,} | {multi_dup} |
| third_event_dataset.csv | {len(sar):,} | {sar.shape[1]} | {sar.location_id.nunique():,} | {sar_dup} |
| flood_risk_real.csv | {len(pilot):,} | {pilot.shape[1]} | {pilot.cell_id.nunique():,} | {pilot_dup} |

Nulls across the {len(required)} required label/feature fields audited in the GFD table: **{nulls}**. Complete fields do not mean observed dry ground truth.

## DFO/GFD event inventory

| Event | Rows | Cells | Observation span | Verified-positive rows | Raw-positive rows | Outside-window rows | Raw-only rows | No-detection rows |
|---|---:|---:|---|---:|---:|---:|---:|---:|
{ev_table}

HP_2005_07_DFO2689 is a secondary, caveated 41-day multi-country composite whose centroid is outside Himachal; it overlaps documented Himachal flood reports but does not provide Himachal-specific cell-day labels. HP_2007_08_DFO156 has a six-day flood-extent composite; it does not identify onset time at daily precision.

## Sentinel-1 event evidence

| Event | Confirmed-class cells | Probable cells | Uncertain cells | Rejected cells | Event-level verdict |
|---|---:|---:|---:|---:|---|
{sar_table}

These are cell-event classes; both 2023 event-level verdicts remain Probable. Rejected means rejected by the project detector rule, not confirmed dry. Uncertain remains unlabeled.

## Findings

- **Labels:** GFD verified positives are sparse and rule-derived, with known spatial-resolution, cloud, snow/ice, and composite-window limitations.
- **Negatives:** status fields include outside_event_window, raw_only, and no_detection. Some have numeric zero labels; they cannot be called verified dry observations.
- **Repeated cells:** {len(shared):,} cells repeat across the two DFO event records. Random row splitting would mix spatially correlated rows.
- **Temporal leakage risk:** daily meteorology can overlap the multi-day extent window. Forecast issue time and target lead time are not established for this supervised label.
- **Validation:** split JSON files are configurations, not real-data evaluation results.
- **Missing independent evidence:** the two 2023 SAR events remain Probable; the 2005 GFD label remains caveated.

## Gate requirements

Before fitting: exact issue-time/lead-time labels; valid-observation masks; independently verified dry controls; more independently adjudicated events; event-held-out plus buffered spatial validation; fold-only preprocessing and threshold selection; per-event calibration and error analysis.

Evidence checked: processed datasets and metadata/split JSON; multi_event_registry.json; PHASE_4_6_FINAL_AUDIT.md; THIRD_EVENT_VALIDATION.md; DATA_QUALITY_REPORT.md; LABEL_QUALITY_REPORT.md; models/metrics.json.
"""
leak=f"""# Feature Leakage Audit

Generated {now}. **Outcome: WARN; real-data training is blocked.**

## Existing software path

The shipped predictor uses the allow-listed schema in src/floodrisk/config.py. Its stateless feature engineering and imputation/scaling/encoding pipeline are fitted inside scikit-learn model pipelines. ID and label columns are not part of the declared predictor list. This supports a no-direct-target-column finding for the existing synthetic pipeline; it is not a completed audit of a real-data training adapter because none was fitted.

## Unresolved real-data leakage and validation risks

| Risk | Evidence | Required control |
|---|---|---|
| Spatial reuse | {len(shared):,} same grid cells repeat across both DFO events and across dates. | Group by cell; add spatial buffers. |
| Event reuse | Two GFD event records; 2005 is a caveated 41-day multi-country composite. | Hold out entire events; acquire more independent events. |
| Target-time overlap | Multi-day flood composites are aligned with daily rainfall without a proven forecast issue time. | Lag all predictors to the forecast issue time; exclude post-onset and target-window data. |
| Negative-label contamination | Numeric zeros include outside-window, raw-only, and no-detection statuses. | Keep these rows unlabeled unless verified as dry under adequate coverage. |
| Spatial prior | Latitude, longitude, static terrain and repeated cells can let random splits memorize location. | Buffered spatial folds nested in event-held-out evaluation. |
| SAR/GFD mismatch | SAR confidence remains a separate evidence label; no second extent product confirms event verdicts. | Do not merge into a binary target. |

## Metric provenance

models/metrics.json has is_synthetic={model_ds.get("is_synthetic")}, {model_ds.get("rows_total",0):,} rows, {model_ds.get("rows_train",0):,} train and {model_ds.get("rows_test",0):,} test rows; generated {now_model}. These are simulated benchmark metrics, not real-data skill.

## Finding

**No real-data model was trained.** Existing pipeline hygiene does not resolve temporal target leakage, uncertain negatives, or event scarcity.
"""
status_table = "\n".join("| "+str(k)+" | "+format(int(v),",")+" | "+{
    "outside_event_window":"Outside the flood interval; not an event-window negative.",
    "raw_only":"Raw detection that failed the verified rule; retain as uncertain/unlabeled.",
    "no_detection":"No mapped detection under source and masks; not proof of dryness.",
    "verified":"Positive under project verification rules; still subject to event/source caveats.",
    "MISSING":"Status absent; review before use."
}.get(k,"Review before use.")+" |" for k,v in sorted(multi_status.items()))
neg = """# Negative Sample Audit

Generated @NOW@. No verified dry/control set is established. Missing detections are not automatically negatives.

## GFD/DFO status counts

| label_status | Rows | Interpretation |
|---|---:|---|
@STATUS_TABLE@

## One-event real-data pilot

flood_risk_real.csv contains only GFD/DFO 3164 for August 2007 on 528 cells. Status counts: @PILOT_STATUS@. The 120 plausible-flood rows are rule-screened positives, not a sufficient labelled training set. no_flood_detected remains detector-specific; outside_window is not a negative; implausible_high_elevation_water is rejected evidence, not dry ground.

## 2023 SAR classes

Across 1,056 cell-event pairs, the Phase 4.6 audit reports 1 Confirmed-class, 17 Probable, 47 Uncertain, and 991 Rejected. Both event-level verdicts remain Probable. Rejected and Uncertain are not negative labels.

## Safe policy

Use a control only when sensor coverage is valid on the relevant dates, independent evidence supports no flood, and the target time window is explicit. Preserve confidence, masks, valid-pixel fraction, source, and date. Do not sample outside-window, masked, raw-only, uncertain, or rejected rows as verified dry. If that leaves too few controls, do not fit a binary classifier.
"""
neg = neg.replace("@NOW@", now).replace("@STATUS_TABLE@", status_table).replace("@PILOT_STATUS@", json.dumps(pilot_status, sort_keys=True))
strategy=f"""# Train/Test Strategy — Real Data

Generated {now}. Existing split JSON files are **configurations only**.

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
| Repeated cells | {len(shared):,} cells repeat; spatial grouping/buffer required. |
| Temporal separation | Event-window labels may overlap daily predictors; issue-time alignment unresolved. |
| Verified controls | Not available at required standard. |
| Real-data metrics | None. |

"""
for name,body in zip(TARGETS,[audit,leak,neg,strategy]):
    (REPORTS/name).write_text(body,encoding="utf-8")
    print("WROTE",name)
print("TRAINING_GATE=NO_GO")



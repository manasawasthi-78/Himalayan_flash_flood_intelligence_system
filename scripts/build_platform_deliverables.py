"""Create new research and quality reports without touching existing outputs."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports"
metrics = json.loads((ROOT / "models/metrics.json").read_text(encoding="utf-8"))
test = metrics.get("test", {})
best = metrics.get("best_model", "unknown")
ds = metrics.get("dataset", {})
comparison_rows = []
for name, row in test.items():
    if isinstance(row, dict):
        comparison_rows.append("| {name} | {f1} | {roc} | {pr} | {precision} | {recall} |".format(
            name=name, f1=row.get("f1", "n/a"), roc=row.get("roc_auc", "n/a"),
            pr=row.get("pr_auc", "n/a"), precision=row.get("precision", "n/a"),
            recall=row.get("recall", "n/a")))
comparison_table = "\n".join(comparison_rows) or "| No stored candidates | n/a | n/a | n/a | n/a | n/a |"
stamp = datetime.now().strftime("%Y-%m-%d")

viva = [
("What is the goal of this project?", "It organizes historical flood evidence and terrain/weather context for Himachal Pradesh. It is a research dashboard, not an operational warning service."),
("What is a flash flood?", "A rapid flood that develops over a short time, often after intense rain or a sudden water release."),
("Why study Himachal Pradesh?", "It is mountainous, has steep terrain and river valleys, and contains documented monsoon flood events in the project data."),
("What does the dashboard show?", "Historical event records, sampled terrain, SAR-derived evidence, rainfall context, model research artifacts and data provenance."),
("What is the main data-integrity rule?", "Never treat a missing observation or a failed detection as a verified dry location."),
("What is the Global Flood Database?", "A satellite-based historical event dataset. The project uses selected DFO/GFD event extents, which have event-window and spatial-resolution limits."),
("What is DFO?", "The Dartmouth Flood Observatory, whose event catalogues are linked to some Global Flood Database records."),
("What is Sentinel-1?", "A radar satellite mission. Radar can collect data through many cloud conditions, useful during monsoon events."),
("What is SAR?", "Synthetic Aperture Radar. It measures radar backscatter rather than visible color, so analysis differs from ordinary photographs."),
("What is RTC?", "Radiometric Terrain Correction, a processing step used to normalize radar measurements and terrain geometry."),
("Are the 2023 events confirmed?", "No. The project registry keeps both 2023 SAR events at Probable because it lacks a second independent flood-extent product."),
("Why is the 2005 event caveated?", "Its GFD/DFO composite spans many days and multiple countries, and its centroid is not a Himachal-specific cell-day label."),
("What does outside event window mean?", "The observation falls outside the catalogued flood interval. It is not a negative example for the event."),
("What does no detection mean?", "The source or detector did not map flood evidence in that location. It does not prove the location stayed dry."),
("What does uncertain mean?", "Available evidence does not support a confident class. It should remain unresolved rather than be forced into a binary label."),
("How many SAR event records are available?", "Two 2023 event records are in the processed Sentinel-1 table; both event-level verdicts are Probable."),
("What is ERA5-Land?", "A historical land-surface reanalysis. In this project it is context from an archive, not a live weather station or forecast feed."),
("What is SRTM?", "A terrain-elevation source. This app uses sampled elevation values, so its 3D surface is a coarse grid representation."),
("What is HydroRIVERS?", "A static global river-network dataset used here to draw local river lines and store river-distance features."),
("Does the app calculate river routing?", "No. A river line overlay is not a hydraulic or hydrological simulation."),
("Is the 3D map a photograph?", "No. It is an interactive Plotly terrain mesh from sampled elevation points, with historical evidence overlays."),
("Why exaggerate vertical relief in 3D?", "The display scales elevation vertically to make mountainous relief visible. Hover values and labels retain the sampled elevation units."),
("Are the map cells high-resolution pixels?", "No. They are project grid cells and sampled points; the terrain is not a continuous fine-resolution DEM."),
("What is a model feature?", "An input variable used by a model, such as rainfall, terrain slope or distance to a river."),
("What is a target label?", "The outcome the model is asked to predict, such as a properly defined flood event in a future time window."),
("Why is real-data training blocked?", "The audited labels lack enough independently adjudicated events and verified dry controls, and forecast-time alignment remains unresolved."),
("Were real-data metrics produced?", "No. No real-data model was fit, so there are no real-data precision, recall, F1, ROC-AUC or PR-AUC values."),
("What do saved benchmark metrics represent?", "They measure the existing pipeline on simulated data only. They do not measure real-world flood prediction skill."),
("What is precision?", "Among the cases predicted positive, the fraction that are truly positive under the chosen labels."),
("What is recall?", "Among the truly positive cases under the chosen labels, the fraction detected by the model."),
("What is F1-score?", "A combined score based on precision and recall. It is not meaningful beyond the quality and representativeness of the test labels."),
("What is ROC-AUC?", "A threshold-independent ranking measure comparing true-positive and false-positive rates across thresholds."),
("What is PR-AUC?", "Area under a precision-recall curve. It can be useful when positive events are relatively rare."),
("What is spatial leakage?", "When nearby or repeated locations appear in both training and test sets, making evaluation look easier than deployment."),
("What is temporal leakage?", "When information from after the prediction issue time or inside the target event window leaks into model inputs."),
("Why hold out entire events?", "It tests whether a model can transfer to an event it did not see during fitting."),
("Why group by location?", "Repeated measurements from the same cell are correlated and should not be split randomly across train and test."),
("What is SHAP?", "A method that attributes a model output among input features for that model. It does not prove cause and effect."),
("Does this project have real-data SHAP?", "No. Existing explanations are tied to the simulated benchmark model, not a real-data-trained flood model."),
("Can rainfall importance prove rainfall caused a flood?", "No. Importance describes model behavior and association, not causal effect."),
("What is a confidence score?", "A measure tied to a defined statistical method and calibration. This dashboard does not claim calibrated real-model confidence."),
("What does the historical replay animate?", "It steps through stored rainfall context and shows event-level SAR evidence. The SAR class is repeated across dates, so it is not a sequence of daily detections."),
("Are before-and-after satellite images available?", "No paired RTC image set is locally available for the viewer. The app shows derived evidence and acquisition metadata only."),
("Can users compare locations?", "Yes, selected sampled cells can be compared on available elevation, rainfall and river-distance fields."),
("Can it compare Kangra and Una risk?", "Not reliably in this checkout: district boundary layers and validated district-level model outputs are absent."),
("Does it identify hospitals or safe roads?", "No. The repository lacks validated facility and road inventories, so the app does not make route-safety claims."),
("What does the research assistant do?", "It searches local project reports and returns matching excerpts with file and line references. It does not generate unsupported answers."),
("What does the PDF export contain?", "A map-like scatter of stored event cells, actual class and rainfall summaries, provenance notes and limitations."),
("Does the app send alerts?", "No. There is no live validated input or real-data operational model, and no notification is sent."),
("What would be needed to train responsibly?", "Independent event labels, verified controls, explicit issue and target times, buffered spatial validation, event-held-out tests and calibration checks."),
("What is the main limitation?", "The project has sparse, uncertain event evidence and no real-data model validation, so operational generalization is unproven."),
]
assert len(viva) >= 50
viva_md = "# Viva Questions and Beginner-Friendly Answers\n\n" + "\n\n".join(
    f"### {i}. {q}\n\n{a}" for i, (q, a) in enumerate(viva, 1)) + "\n"

slides = [
"Title and research question", "Himalayan flash-flood context and motivation",
"Project objectives and scope", "System architecture and existing pipeline",
"Study area and local boundary / river layers", "Data inventory and provenance",
"GFD/DFO event labels and caveats", "Sentinel-1 RTC workflow and 2023 evidence",
"Terrain and rainfall feature preparation", "Dataset readiness and negative-sample audit",
"Why real-data model training is currently NO-GO", "Synthetic benchmark results, explicitly separated",
"Interactive Streamlit dashboard and maps", "Explainability scope and limitations",
"Feature availability, future data needs and conclusion"]
slides_md = "# Project Presentation Outline\n\n" + "\n".join(
    f"{i}. **{title}** — key content, one visual, and the evidence or caveat to present." for i, title in enumerate(slides, 1)) + "\n"

matrix = """# Feature Availability Matrix

Status meanings: **Implemented** = working against local project sources; **Partially Implemented** = a constrained version works with explicit scope limits; **Planned** = not currently implemented; **Unavailable** = required data or validated method is absent.

| Feature | Status | Evidence / scope |
|---|---|---|
| Reference-inspired midnight dashboard and card layout | Partially Implemented | Existing Streamlit overview was refined; original reference image is not mounted for pixel-difference comparison. |
| 12-page platform navigation | Implemented | Six reference header tabs plus main sidebar and additional-module section. |
| Interactive 2D map | Implemented | Local Himachal boundary, HydroRIVERS cache, cell elevation, GFD/SAR evidence, date and layer controls, cell inspection and shared selection state. |
| Interactive 3D terrain | Partially Implemented | Plotly mesh from sampled SRTM-derived elevation and optional approximate HydroRIVERS drape; coarse cell surface, not a continuous high-resolution DEM. |
| Synchronized 2D/3D cell selection | Partially Implemented | Shared selected-cell state across map pages. |
| Historical event replay | Partially Implemented | Steps through stored rainfall and metadata acquisition dates; SAR class is event-level and fixed across repeated daily rows. |
| Rainfall anomaly view | Partially Implemented | Event-window standardized variation; not a climatology or forecast. |
| Historical evidence threshold configuration | Partially Implemented | Configurable comparison against event-level SAR positive-cell counts; no live alert or notification. |
| Sentinel-1 derived evidence review | Implemented | Local class counts, coverage, valid-mask and granule metadata. |
| Paired satellite-image comparison | Unavailable | No paired local RTC imagery set for the UI viewer. |
| Interactive cell comparison | Implemented | Descriptive comparison of sampled elevation, rainfall and river distance. |
| Terrain profile | Partially Implemented | Straight-line transect through sampled cells; not a routed river profile. |
| Named district risk comparison | Unavailable | District boundaries and validated district-level model predictions are absent. |
| Settlements / hospitals / roads vulnerability | Unavailable | No local validated POI or road inventory. |
| River-basin intelligence | Planned | No local watershed delineation or basin dataset in the dashboard. |
| Existing prediction workflow | Partially Implemented | What-if score from the saved synthetic model; clearly not a real forecast. |
| Real-data flood prediction | Unavailable | Phase 4.7 training gate is NO-GO; no real-data model was fitted. |
| Risk uncertainty / calibrated confidence | Unavailable | No validated real-data model or calibration supports it. |
| Model laboratory | Partially Implemented | Saved synthetic benchmark comparisons only; no real-data evaluation. |
| Explainable AI / SHAP | Partially Implemented | Existing outputs describe the synthetic benchmark model only; no causal claims. |
| Project research assistant | Partially Implemented | Local lexical retrieval with file and line citations; no generative model. |
| Evidence summary PDF | Implemented | Generates a local PDF with actual event-cell plot, rainfall summary and provenance caveats. |
| Dataset and report downloads | Implemented | Download buttons use local project files. |
| Operational alerts / notifications | Unavailable | No live validated feed or real-trained operational model. |
| Hindi/English interface | Planned | English UI is present; complete translation is not implemented. |
| IoT sensor integration | Planned | No device credentials, telemetry stream or hardware interface configured. |
| Accessibility | Partially Implemented | Native keyboard-accessible Streamlit controls and legends; no full WCAG audit. |
| Responsive desktop-first layout | Partially Implemented | Streamlit columns adapt; pixel comparison target is unavailable. |
"""

reports = {
"REAL_DATA_MODEL_REPORT.md": f"""# Real-Data Model Report

Generated {stamp}. **No real-data model was trained.**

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
""",
"MODEL_COMPARISON_REAL_DATA_ADDENDUM.md": f"""# Model Comparison — Real-Data Addendum

## Real-data comparison

None. No real-data model has been trained or evaluated; real-data performance is not available.

## Existing synthetic benchmark

The table below is copied from the saved evaluation artifact. It is **synthetic benchmark data**, not flood-event evidence and not a claim of operational skill. Best saved benchmark: **{best}**. Synthetic dataset rows: {ds.get('rows_total','unknown')}.

| Candidate | F1 | ROC-AUC | PR-AUC | Precision | Recall |
|---|---:|---:|---:|---:|---:|
{comparison_table}

The existing case-insensitive Windows path `reports/model_comparison.md` contains the saved benchmark ranking; it is **synthetic only**. Source: `models/metrics.json`; generated {metrics.get('generated_at','date not recorded')}. Artifact dataset is synthetic={ds.get('is_synthetic','unknown')}.
""",
"GENERALIZATION_REPORT.md": """# Generalization Report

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
""",
"ERROR_ANALYSIS.md": """# Error Analysis

## Real-data errors

Unavailable. There is no real-data model and no real-data confusion matrix. The project must not characterize label disagreements as model false positives or false negatives.

## Data/evidence errors to resolve

1. Preserve GFD statuses separately: verified positives, raw-only evidence, no detection, outside event window, and missing.
2. Keep SAR cell confidence levels Confirmed, Probable, Uncertain, Rejected; event-level verdict remains Probable for each 2023 record.
3. Audit spatial registration, valid-pixel masks, cloud/snow effects in GFD, and terrain layover/shadow constraints in SAR.
4. Separate event-date evidence from meteorological context; do not infer daily SAR label changes from repeated event-level classes.

## Synthetic artifact

Existing false-negative and calibration artifacts belong to the simulated benchmark pipeline. They may be used to inspect software behavior, but not to claim error rates on Himachal events. Keep them labelled synthetic in future presentations.
""",
"EXPLAINABLE_AI_REPORT.md": """# Explainable AI Report

## Scope

Existing feature-importance and SHAP artifacts are associated with the saved synthetic benchmark model. No real-data-trained flood model exists, so the platform provides no real-event local explanation.

## Available methods

The repository includes a saved SHAP summary and importance outputs for the synthetic pipeline. The dashboard can render them as a description of that model's behavior. Any explanation should include the model name, dataset status, input row and output threshold.

## Interpretation limits

SHAP and feature importance decompose a fitted model's output or reliance on features; they do not establish causality or hydrological mechanism. Correlated rainfall, terrain and location variables can share or distort attribution. Feature values outside training support should not be interpreted confidently.

## Future real-data requirement

After the training gate passes, regenerate global SHAP, dependence and local explanation plots from the exact real-data model and held-out event rows; retain feature schema and experiment hash; audit physical plausibility and label uncertainty. Do not reuse synthetic explanations.
""",
"FEATURE_BEHAVIOR_REPORT.md": """# Feature Behavior Report

## Existing behavior outputs

The repository contains response curves, rainfall summaries and monotonicity diagnostics generated within the existing benchmark pipeline. Their dataset status is synthetic. They are software/pipeline diagnostics, not empirical evidence about real flood physics.

## Data-backed descriptive context

Processed event tables contain rainfall, soil moisture, temperature, humidity, sampled elevation, slope, river distance and drainage-density fields. These are associated with event records and have source- and time-support limitations. The dashboard may describe distributions but should not claim causal effect.

## Physical-plausibility checks before real training

- Confirm units and temporal aggregation for each meteorological field.
- Verify terrain and river features against source resolution and cell location.
- Check monotonicity only where physically justified and avoid treating it as proof.
- Inspect high-elevation positives and snow/ice contamination against source masks.
- Compare feature dependence across independently held-out events.

No causal interpretation is supported by the current project outputs.
""",
"FEATURE_AVAILABILITY_MATRIX.md": matrix,
"DASHBOARD_TEST_REPORT.md": """# Dashboard Test Report

## Automated checks

| Check | Result | Notes |
|---|---|---|
| Python syntax compile | PASS | `app/streamlit_app.py` and `app/intelligence_pages.py` compiled. |
| Streamlit AppTest initial load | PASS | No app exceptions. |
| Page-route smoke tests | PASS | 12 routes rendered with zero Streamlit exceptions. |
| 2D map | PASS | Interactive Plotly cell map, local boundary/rivers, controls, location comparison and sampled terrain profile rendered in AppTest. |
| 3D Explorer | PASS | Existing interactive Plotly terrain route rendered with optional approximate river drape. |
| Historical replay | PASS | Historical rainfall, event-window anomaly and evidence charts rendered; caveat shown. |
| Satellite intelligence | PASS | Local coverage/class and granule views rendered. |
| PDF/file downloads | PASS | Five download buttons registered in Reports & Downloads, including generated PDF. |
| Prediction workflow | PASS | Existing prediction page rendered three Plotly charts without exceptions. |
| Dependency consistency | PASS | `pip check` reported no broken requirements in this environment. |
| Local app HTTP health | PASS | Streamlit returned HTTP 200 on the configured local port. |
| Browser screenshot | PASS | Chrome captured `reports/dashboard-final-1648x923.png` at 1648 × 923 and `reports/dashboard-final-fullpage.png`; all overview cards are visible. |
| Browser visual comparison | WARN | Original reference image was not present at the supplied `/mnt/data/...` path; exact image-difference comparison could not be performed. |
| Browser console inspection | WARN | Streamlit AppTest passed; console inspection is not represented as completed. |

AppTest also rendered Dashboard, Prediction, 2D Map, 3D Explorer, Historical Event Replay, Satellite Intelligence, Model Insights, Explainability, Data & Provenance, Research Center, Reports & Downloads and Settings.

## Data integrity

No real-data model was trained. Current model outputs and existing benchmark metrics are explicitly synthetic. No live alert or satellite-image comparison is presented.
""",
"FINAL_QUALITY_AUDIT.md": """# Final Quality Audit

## Stage summary

| Stage | Status | Result |
|---|---|---|
| 1. Inspect and back up | PASS | Existing Streamlit app, datasets, model artifacts and reports inventoried; pre-platform backup archive preserved. |
| 2. Dataset readiness | PASS / NO-GO | Four Phase 4.7 reports created; real-model training correctly blocked by uncertain labels, controls, event scarcity and time leakage risk. |
| 3. Reference-matching UI | WARN | Existing dashboard remains reference-inspired; supplied original image was unavailable for a direct pixel comparison. |
| 4. Geospatial views | PASS / PARTIAL | Interactive local 2D map and existing 3D sampled terrain work; resolution and source limitations are displayed. |
| 5. Advanced features | PARTIAL | Historical replay, SAR evidence review, location comparison, local report retrieval and evidence PDF implemented; imagery and impact layers unavailable. |
| 6. Real-data model training | NOT RUN | Phase 4.7 gate is NO-GO; fitting would not be scientifically justified. |
| 7. Explainable AI | PARTIAL | Existing XAI outputs correspond to a synthetic model only. |
| 8. Dashboard integration/testing | PASS / WARN | AppTest routes passed; browser console and reference-image comparison are not claimed. |
| 9. Academic documentation | PASS | Technical report, paper draft, slide outline and 50 viva Q&A prepared. |
| 10. Final visual/scientific audit | PASS / WARN | Data integrity caveats recorded; exact reference image was not available to compare. |

## Integrity checklist

- No real-data metrics or trained models are claimed.
- Synthetic benchmark metrics are labelled synthetic.
- Historical observations are not labelled current conditions.
- The SAR replay does not animate event-level labels as daily satellite detections.
- Missing detections and outside-window rows are not described as verified dry.
- No fabricated satellite imagery, operational alert, route-safety claim or district prediction is shown.

## Remaining limitations

No live validated rainfall feed, paired RTC image viewer, district boundary layer, POI/road inventory, real-data model, calibrated uncertainty, or independent SAR extent confirmation exists in the checked-out project.
""",
"FINAL_TECHNICAL_REPORT.md": """# Final Technical Report

## Abstract

This project is a research dashboard for historical Himalayan flood evidence. It joins selected Global Flood Database / Dartmouth Flood Observatory event extents, Sentinel-1 RTC-derived cell evidence, ERA5-Land historical variables, sampled SRTM-derived terrain and HydroRIVERS. The interactive Streamlit application provides overview analytics, 2D mapping, sampled 3D terrain, event-context replay, evidence inspection, provenance, research retrieval and downloads. A Phase 4.7 audit found the real-data labels and controls insufficient for defensible supervised training. The saved model and metrics remain synthetic; no real-data skill or operational early-warning capability is claimed.

## Introduction and problem statement

Mountain flash floods are difficult to observe because events can be localized, rapid and affected by steep terrain. This project organizes available historical evidence for exploratory research while preserving event and source limitations. Its current task is data integration and transparent investigation, not operational forecasting.

## Objectives

1. Preserve the existing Streamlit and machine-learning pipeline.
2. Provide a dark research dashboard with interactive geospatial views.
3. Keep source, date, class confidence and missingness visible.
4. Audit whether historical labels support real-data training.
5. Document unavailable features and next validation gates.

## Literature and data context

Satellite event catalogues can support historical flood mapping, but event extents and pixel resolution do not automatically define daily forecast labels. Tellman et al. describe the Global Flood Database as a collection of 913 satellite-mapped flood events from 2000–2018 at 250 m; the local project must retain its event-composite caveats. HydroRIVERS supplies a generalized network derived from HydroSHEDS and is used here as static river context. Sentinel-1 RTC evidence is used as event-level supporting evidence, not as a real-time service. References appear at the end.

## Study area

Himachal Pradesh, India. The repository includes a local state boundary and a cached HydroRIVERS subset. Study cells and event records reflect the available datasets, not full administrative or population coverage.

## Data acquisition and provenance

- GFD/DFO raster/event files in `data/raw/real/gfd/` and processed tables.
- Sentinel-1 RTC-derived evidence and acquisition metadata in project reports and `third_event_dataset.csv`.
- ERA5-Land fields from the Open-Meteo historical archive.
- Sampled SRTM-derived elevation/slope values and cached HydroRIVERS lines.
- Some external sources require credentials; missing downloads are recorded in provenance reports.

## Preprocessing and labels

The existing pipeline preserves Confirmed, Probable, Uncertain and Rejected SAR cell classes and separate GFD status fields. Outside-event-window, raw-only and no-detection records are not converted to verified dry labels. Event-composite duration and coverage affect interpretation.

## Feature engineering

Available tables include rainfall, soil moisture, temperature, humidity, elevation, slope, river distance and drainage-density fields. The synthetic model pipeline has a declared feature schema and fitted preprocessing. That software design does not fix unresolved time alignment and label limitations in a future real-data adapter.

## Methodology and model development

The bundled classifier is a synthetic benchmark. Phase 4.7 audited label status, repeated cells, duplicate keys, event overlap, temporal alignment, spatial validation and feature leakage. The gate is NO-GO, so logistic regression, random forest, HistGradientBoosting, XGBoost/LightGBM real-data experiments were not run.

## Validation and results

Real-data evaluation metrics are unavailable. Saved benchmark results are explicitly synthetic and can only be used to inspect pipeline behavior. No performance claim about Himalayan flood prediction is made.

## Explainability

Existing SHAP and feature-importance files describe the synthetic benchmark model. They are not explanations of real event outcomes and do not establish causation.

## Dashboard architecture

The existing Streamlit app is modularized with a data-backed page module. Plotly provides 2D cell maps/charts and the existing 3D terrain mesh. Local processed CSV/JSON and cached river/boundary assets are read with Streamlit caching. The research search is extractive, returning local report excerpts with filenames and line citations. The PDF download contains project evidence summaries and limitations.

## Limitations and future work

Sparse and uncertain labels, no verified dry control set, two Probable SAR events, 2005 GFD caveat, coarse sampled terrain, no raw paired RTC image viewer, no live feeds, absent POI/road layers, no real model, no calibrated uncertainty and no hydrological routing. Future work begins with independent event adjudication and issue-time labels, then spatially buffered event-held-out evaluation.

## References

1. Tellman, B. et al. (2021). “Satellite imaging reveals increased proportion of population exposed to floods.” *Nature*, 596, 80–86. DOI: https://doi.org/10.1038/s41586-021-03695-w
2. HydroSHEDS. “HydroRIVERS.” Product and technical documentation: https://www.hydrosheds.org/products/hydrorivers
3. Project source and audit reports: `reports/DATA_PROVENANCE.md`, `reports/PHASE_4_6_FINAL_AUDIT.md`, `reports/THIRD_EVENT_VALIDATION.md`, `reports/DATASET_READINESS_REPORT.md`.
""",
"RESEARCH_PAPER_DRAFT.md": """# Research Paper Draft

## Title

Historical Flood Evidence Integration and Readiness Assessment for a Himalayan Flash-Flood Intelligence Dashboard

## Abstract

This study documents a data-integration and dashboard project for historical Himalayan flood evidence. The platform combines selected GFD/DFO event records, Sentinel-1 RTC-derived cell evidence, ERA5-Land historical context, sampled terrain and river-network data. A readiness audit finds that labels do not yet support a defensible real-data forecast model: event extents are temporally composite, negative controls are not independently verified, and independent events are limited. Therefore, the contribution is a transparent research interface and dataset-readiness assessment rather than a validated prediction model. Results from the saved synthetic benchmark are kept separate from real observations.

## 1. Introduction

Historical satellite evidence is useful for describing inundation, but event mapping and forecasting are different tasks. A forecast dataset needs explicit issue times, target windows, adequate sensor coverage and independently assessed outcomes. This project makes those distinctions visible in an interactive Himachal Pradesh dashboard.

## 2. Objectives and contribution

The work preserves the existing Streamlit pipeline, integrates local historical evidence, builds interactive 2D/3D views, audits labels and provides reproducible documentation. It does not claim operational forecasting or calibrated real-world skill.

## 3. Related work

The Global Flood Database provides satellite-derived event maps for large historical events; its event-maximum extent and spatial resolution require care when creating local daily labels. Sentinel-1 radar-derived mapping offers a complementary event-evidence source, while terrain and river datasets provide geographic context. HydroRIVERS is generalized network context rather than a hydraulic model.

## 4. Study area and data

The study area is Himachal Pradesh. Local sources include GFD/DFO event files, two 2023 SAR evidence events, ERA5-Land archive variables, sampled SRTM-derived terrain and HydroRIVERS. Exact source status and gaps are catalogued in `reports/DATA_PROVENANCE.md`.

## 5. Methods

The dashboard uses processed event-cell tables and source metadata. SAR cell classes remain Confirmed, Probable, Uncertain or Rejected; GFD statuses remain distinct. A Phase 4.7 audit checks duplicated event-cell-date keys, repeated locations, negative-label interpretation, temporal leakage and split design. No real model is fitted because readiness fails.

## 6. Results

Two GFD/DFO events and two Probable 2023 SAR event records are available in the audited project. The repeated cell grid and event-composite support do not establish event-held-out predictive performance. Real-data precision, recall, F1, ROC-AUC and PR-AUC are not available. Synthetic metrics are reported separately in the model-comparison document.

## 7. Explainability and dashboard

Existing SHAP output is for the synthetic benchmark only. The app provides a 2D map, interactive sampled 3D terrain, historical context replay, satellite-evidence metadata, local source retrieval and a downloadable evidence PDF.

## 8. Limitations

The small event count, uncertain labels, lack of verified dry controls, multi-day composites, absent issue-time protocol, coarse terrain sampling, missing paired imagery and lack of operational inputs limit inference. No causal, vulnerability, route-safety or live-warning claim is supported.

## 9. Conclusion and future work

The platform improves inspection and transparency, while the readiness audit prevents unsupported real-data model claims. Next steps are independent event adjudication, verified control observations, temporal alignment and buffered event-held-out model evaluation.

## References

Tellman, B. et al. (2021), *Nature* 596, 80–86, https://doi.org/10.1038/s41586-021-03695-w. HydroSHEDS HydroRIVERS product documentation, https://www.hydrosheds.org/products/hydrorivers. See project provenance and audit reports for local evidence.
""",
"VIVA_QUESTIONS.md": viva_md,
"PROJECT_PRESENTATION_OUTLINE.md": slides_md,
"FINAL_PROJECT_SUMMARY.md": """# Final Project Summary

The existing Streamlit Himalayan flood project now has a research-oriented intelligence dashboard with a 2D local boundary/river/evidence map, an existing interactive 3D sampled-terrain explorer, a historical rainfall-context replay, Sentinel-1 evidence metadata, a local report search with citations, and an evidence-summary PDF download.

The data audit found that real-data training is **NO-GO**. No real model was trained and no real-data evaluation metrics exist. The saved model and XAI artifacts are synthetic benchmark outputs only. Both 2023 SAR event verdicts remain Probable; the 2005 event is caveated. Missing detections are not verified negatives.

Feature status and test details are in `FEATURE_AVAILABILITY_MATRIX.md`, `DASHBOARD_TEST_REPORT.md` and `FINAL_QUALITY_AUDIT.md`. Start locally with:

```powershell
Set-Location -LiteralPath 'C:\\Users\\manas\\OneDrive\\Documents\\New project'
& '.\\.venv\\Scripts\\python.exe' -m streamlit run app/streamlit_app.py --server.headless true --server.port 8501
```
""",
"PROJECT_COMPLETION_REPORT.md": """# Project Completion Report

## Stage log

| Stage | Status | Completed / reason |
|---|---|---|
| 1. Inspect and back up | PASS | Existing repository, data, model artifacts and environment inspected; pre-platform archive retained. |
| 2. Dataset readiness | PASS / NO-GO | Phase 4.7 audits completed; no real training allowed by current evidence quality. |
| 3. Dashboard redesign | PASS / WARN | Existing app updated with new views and navigation; exact target image was not mounted for direct comparison. |
| 4. 2D/3D visualization | PASS / PARTIAL | Local interactive 2D map plus existing 3D sampled terrain; limitations are labelled. |
| 5. Unique features | PARTIAL | Event-context replay, SAR evidence, location comparison, source retrieval and PDF export; missing imagery/impact layers are unavailable. |
| 6. Real-data models | NOT RUN | Readiness gate NO-GO. |
| 7. Explainability | PARTIAL | Existing synthetic-model explanations only. |
| 8. Integration and tests | PASS / WARN | AppTest route checks completed; see test report for browser-comparison limits. |
| 9. Academic package | PASS | Technical report, paper draft, 15-slide outline and 50 viva questions created. |
| 10. Final audit | PASS / WARN | Scientific limits documented; pixel-perfect comparison awaits an accessible reference image. |

## Model and metric status

No models were trained during this transformation. No real-data evaluation metrics are available. `models/metrics.json` and existing model artifacts are retained and labelled synthetic.

## Deliverables

See the technical report, research-paper draft, viva Q&A, presentation outline, readiness/leakage/negative-sample/split reports, feature matrix, test report and quality audit under `reports/`.
""",
}

targets = sorted(set(reports) - {"DATASET_READINESS_REPORT.md", "FEATURE_LEAKAGE_AUDIT.md",
    "NEGATIVE_SAMPLE_AUDIT.md", "TRAIN_TEST_STRATEGY.md"})
existing = [name for name in targets if (OUT / name).exists()]
if existing:
    raise FileExistsError(f"Refusing to overwrite existing reports: {existing}")
for name, body in reports.items():
    if name in targets:
        (OUT / name).write_text(body.rstrip() + "\n", encoding="utf-8")
        print("WROTE", name)
print("VIVA_COUNT", len(viva), "SLIDE_COUNT", len(slides))

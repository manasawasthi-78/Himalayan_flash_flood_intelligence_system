# Final Technical Report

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

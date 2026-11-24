# Research Paper Draft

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

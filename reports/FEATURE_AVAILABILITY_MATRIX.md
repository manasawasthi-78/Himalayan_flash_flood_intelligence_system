# Feature Availability Matrix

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

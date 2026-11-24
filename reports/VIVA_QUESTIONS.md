# Viva Questions and Beginner-Friendly Answers

### 1. What is the goal of this project?

It organizes historical flood evidence and terrain/weather context for Himachal Pradesh. It is a research dashboard, not an operational warning service.

### 2. What is a flash flood?

A rapid flood that develops over a short time, often after intense rain or a sudden water release.

### 3. Why study Himachal Pradesh?

It is mountainous, has steep terrain and river valleys, and contains documented monsoon flood events in the project data.

### 4. What does the dashboard show?

Historical event records, sampled terrain, SAR-derived evidence, rainfall context, model research artifacts and data provenance.

### 5. What is the main data-integrity rule?

Never treat a missing observation or a failed detection as a verified dry location.

### 6. What is the Global Flood Database?

A satellite-based historical event dataset. The project uses selected DFO/GFD event extents, which have event-window and spatial-resolution limits.

### 7. What is DFO?

The Dartmouth Flood Observatory, whose event catalogues are linked to some Global Flood Database records.

### 8. What is Sentinel-1?

A radar satellite mission. Radar can collect data through many cloud conditions, useful during monsoon events.

### 9. What is SAR?

Synthetic Aperture Radar. It measures radar backscatter rather than visible color, so analysis differs from ordinary photographs.

### 10. What is RTC?

Radiometric Terrain Correction, a processing step used to normalize radar measurements and terrain geometry.

### 11. Are the 2023 events confirmed?

No. The project registry keeps both 2023 SAR events at Probable because it lacks a second independent flood-extent product.

### 12. Why is the 2005 event caveated?

Its GFD/DFO composite spans many days and multiple countries, and its centroid is not a Himachal-specific cell-day label.

### 13. What does outside event window mean?

The observation falls outside the catalogued flood interval. It is not a negative example for the event.

### 14. What does no detection mean?

The source or detector did not map flood evidence in that location. It does not prove the location stayed dry.

### 15. What does uncertain mean?

Available evidence does not support a confident class. It should remain unresolved rather than be forced into a binary label.

### 16. How many SAR event records are available?

Two 2023 event records are in the processed Sentinel-1 table; both event-level verdicts are Probable.

### 17. What is ERA5-Land?

A historical land-surface reanalysis. In this project it is context from an archive, not a live weather station or forecast feed.

### 18. What is SRTM?

A terrain-elevation source. This app uses sampled elevation values, so its 3D surface is a coarse grid representation.

### 19. What is HydroRIVERS?

A static global river-network dataset used here to draw local river lines and store river-distance features.

### 20. Does the app calculate river routing?

No. A river line overlay is not a hydraulic or hydrological simulation.

### 21. Is the 3D map a photograph?

No. It is an interactive Plotly terrain mesh from sampled elevation points, with historical evidence overlays.

### 22. Why exaggerate vertical relief in 3D?

The display scales elevation vertically to make mountainous relief visible. Hover values and labels retain the sampled elevation units.

### 23. Are the map cells high-resolution pixels?

No. They are project grid cells and sampled points; the terrain is not a continuous fine-resolution DEM.

### 24. What is a model feature?

An input variable used by a model, such as rainfall, terrain slope or distance to a river.

### 25. What is a target label?

The outcome the model is asked to predict, such as a properly defined flood event in a future time window.

### 26. Why is real-data training blocked?

The audited labels lack enough independently adjudicated events and verified dry controls, and forecast-time alignment remains unresolved.

### 27. Were real-data metrics produced?

No. No real-data model was fit, so there are no real-data precision, recall, F1, ROC-AUC or PR-AUC values.

### 28. What do saved benchmark metrics represent?

They measure the existing pipeline on simulated data only. They do not measure real-world flood prediction skill.

### 29. What is precision?

Among the cases predicted positive, the fraction that are truly positive under the chosen labels.

### 30. What is recall?

Among the truly positive cases under the chosen labels, the fraction detected by the model.

### 31. What is F1-score?

A combined score based on precision and recall. It is not meaningful beyond the quality and representativeness of the test labels.

### 32. What is ROC-AUC?

A threshold-independent ranking measure comparing true-positive and false-positive rates across thresholds.

### 33. What is PR-AUC?

Area under a precision-recall curve. It can be useful when positive events are relatively rare.

### 34. What is spatial leakage?

When nearby or repeated locations appear in both training and test sets, making evaluation look easier than deployment.

### 35. What is temporal leakage?

When information from after the prediction issue time or inside the target event window leaks into model inputs.

### 36. Why hold out entire events?

It tests whether a model can transfer to an event it did not see during fitting.

### 37. Why group by location?

Repeated measurements from the same cell are correlated and should not be split randomly across train and test.

### 38. What is SHAP?

A method that attributes a model output among input features for that model. It does not prove cause and effect.

### 39. Does this project have real-data SHAP?

No. Existing explanations are tied to the simulated benchmark model, not a real-data-trained flood model.

### 40. Can rainfall importance prove rainfall caused a flood?

No. Importance describes model behavior and association, not causal effect.

### 41. What is a confidence score?

A measure tied to a defined statistical method and calibration. This dashboard does not claim calibrated real-model confidence.

### 42. What does the historical replay animate?

It steps through stored rainfall context and shows event-level SAR evidence. The SAR class is repeated across dates, so it is not a sequence of daily detections.

### 43. Are before-and-after satellite images available?

No paired RTC image set is locally available for the viewer. The app shows derived evidence and acquisition metadata only.

### 44. Can users compare locations?

Yes, selected sampled cells can be compared on available elevation, rainfall and river-distance fields.

### 45. Can it compare Kangra and Una risk?

Not reliably in this checkout: district boundary layers and validated district-level model outputs are absent.

### 46. Does it identify hospitals or safe roads?

No. The repository lacks validated facility and road inventories, so the app does not make route-safety claims.

### 47. What does the research assistant do?

It searches local project reports and returns matching excerpts with file and line references. It does not generate unsupported answers.

### 48. What does the PDF export contain?

A map-like scatter of stored event cells, actual class and rainfall summaries, provenance notes and limitations.

### 49. Does the app send alerts?

No. There is no live validated input or real-data operational model, and no notification is sent.

### 50. What would be needed to train responsibly?

Independent event labels, verified controls, explicit issue and target times, buffered spatial validation, event-held-out tests and calibration checks.

### 51. What is the main limitation?

The project has sparse, uncertain event evidence and no real-data model validation, so operational generalization is unproven.

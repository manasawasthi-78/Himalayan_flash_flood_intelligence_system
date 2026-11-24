# Geospatial Validation Report

**Audit date:** 24 November 2026  
**Script:** `scripts/validate_geospatial.py`  
**Machine-readable result:** `reports/geospatial_validation.json`

## Result: PASS with stated resolution limitations

| Validation | Result | Finding |
| --- | --- | --- |
| Boundary geometry | PASS | The local Himachal Pradesh boundary is a Polygon. |
| Sentinel-1 sampled cells | PASS | 528 unique cells; 528/528 lie inside the supplied boundary. Longitude range 75.65–78.95, latitude range 30.45–33.15. |
| GFD/DFO sampled cells | PASS | 528 unique cells; 528/528 lie inside the supplied boundary and use the same coordinate extent. |
| Cross-view selection | PASS | Selected cell `HP_30.40N_77.50E` was retained when switching from Dashboard 3D terrain to 3D Explorer 2D cells. No Streamlit exception occurred. |
| 2D projection | PASS | The 2D map uses Plotly geographic Mercator with longitude/latitude source coordinates. |
| 3D spatial display | PASS | The 3D map derives a local equirectangular kilometre frame about 77.2 E, 31.7 N; hover content retains source longitude/latitude. |
| Terrain interpretation | WARN | The mesh interpolates sampled cell centres. Elevation is visually exaggerated 2.5x and cannot be used as a high-resolution DEM, hydraulic surface, or route-safety analysis. |
| River interpretation | WARN | HydroRIVERS paths are a contextual overlay. In 3D, a nearest-sampled-cell elevation drape is an approximate visual placement, not a surveyed channel profile. |

## Evidence semantics

- **Historical GFD/DFO evidence** is labelled independently of Sentinel-1 records.
- **SAR evidence** retains `Confirmed`, `Probable`, `Uncertain`, and `Rejected` classes; the 2023 event-level status remains **Probable**.
- **Model output** is not rendered as valid operational flood risk. Saved model panels are explicitly synthetic benchmarks.

## Selection and profile constraints

Map point selection is consistent between the tested overview and Explorer view because both retain `selected_terrain_cell`. Plotly click events may be unavailable in keyboard-only or static export contexts; the labelled cell selector remains the reliable inspection control. Elevation profiles are sampled terrain-context profiles only and should not be interpreted as surveyed river thalwegs.


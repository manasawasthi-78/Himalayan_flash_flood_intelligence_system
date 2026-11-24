# Performance Report

**Audit date:** 24 November 2026  
**Method:** `scripts/profile_dashboard.py` using Streamlit AppTest in the existing Python 3.12 environment.  
**Result artifact:** `reports/performance_profile.json`

## Result: PASS with memory-monitoring warning

| Route | Cached render time (s) | Plotly charts | Exceptions | AppTest process RSS (MiB) |
| --- | ---: | ---: | ---: | ---: |
| Initial dashboard | 2.953 | 4 | 0 | 274.0 |
| Dashboard | 0.255 | 4 | 0 | 308.3 |
| 2D Map | 0.354 | 3 | 0 | 354.9 |
| 3D Explorer | 0.260 | 1 | 0 | 381.9 |
| Historical Event Replay | 0.277 | 3 | 0 | 383.6 |
| Satellite Intelligence | 0.114 | 1 | 0 | 386.6 |
| Reports & Downloads | 1.246 | 0 | 0 | 471.1 |

The test process began at 68.4 MiB RSS. These are server-side AppTest timings, not browser paint, GPU, network, or whole-system measurements.

## Actions in place

- CSV, metadata, boundary, and sampled-grid reads use Streamlit caching.
- HydroRIVERS is held as a cached resource; bounded reusable plot paths avoid drawing every river feature on each rerun.
- 3D mesh construction uses the existing 528 sampled cells instead of an unbounded raster.
- The report/download view performs its heavier artifact work only when that route is selected.

## Warnings and laptop guidance

- **WARN:** RSS increases across a single synthetic AppTest session, particularly after the report/download route. This reflects retained Python/plot/cache allocations; it is not a calibrated browser memory measurement.
- On a normal Windows laptop, open only one Explorer session at a time and restart the local Streamlit process if repeated long research sessions cause memory pressure.
- Do not replace the bounded river rendering with a full-resolution network or unbounded DEM without profiling again.
- The browser console had no errors; one Canvas2D readback advisory from Plotly remains non-blocking.


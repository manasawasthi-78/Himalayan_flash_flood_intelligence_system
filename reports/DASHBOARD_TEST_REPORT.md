# Dashboard Test Report

## Automated checks

| Check | Result | Notes |
|---|---|---|
| Python syntax compile | PASS | `app/streamlit_app.py` and `app/intelligence_pages.py` compiled. |
| Streamlit AppTest initial load | PASS | No app exceptions. |
| Page-route smoke tests | PASS | 12 routes rendered with zero Streamlit exceptions. |
| GFD / DFO map source switch | PASS | The 2D map source selector switched to the local GFD/DFO event table without exceptions. |
| Sidebar module navigation | PASS | Additional module radio callback routed to Historical Event Replay successfully. |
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

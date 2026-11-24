# Himalayan Flash Flood Intelligence Platform

> Research-grade geospatial intelligence dashboard for exploring historical Himalayan flood evidence — designed with scientific caveats, provenance, and reproducibility first.

![Python](https://img.shields.io/badge/Python-3.10--3.12-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-geospatial%20analytics-3F4F75?logo=plotly&logoColor=white)
![Status](https://img.shields.io/badge/status-research%20prototype-23D5AB)

<p align="center">
  <img src="reports/dashboard-final-1648x923.png" alt="Himalayan Flash Flood Intelligence Platform dashboard" width="100%" />
</p>

## Why this project stands out

This is not a generic dashboard mock-up. It combines an interactive Streamlit interface with a transparent research workflow for Himalayan flash-flood intelligence:

- Interactive 2D evidence map and 3D sampled Himalayan terrain explorer.
- Historical GFD/DFO and Sentinel-1-derived evidence, rainfall context, elevation, and HydroRIVERS overlays.
- Cell-level inspection, event replay, location comparison, terrain profile, provenance views, and downloadable local research artifacts.
- A premium dark, desktop-first dashboard with a reproducible 1648 × 923 visual QA capture.
- Explicit separation of historical observations, probable SAR evidence, synthetic benchmark artifacts, and unavailable live risk.
- Reproducible geospatial, performance, navigation, functional, console, and deployment checks.

## Important research integrity notice

**This repository is a research and portfolio project — not an operational flood-warning system.**

Phase 4.7 reached a **NO-GO** decision for real-data ML training because the current records lack sufficient independent adjudicated event extents, verified dry controls, reliable temporal targets, and leakage-safe validation. The bundled saved predictor, metrics, comparison outputs, and SHAP artifacts come from a **synthetic benchmark** and are labelled accordingly in the UI.

The app does **not** issue live alerts, live rainfall values, operational forecasts, safe-route claims, or validated real-world risk scores.

## Highlights

| Area | What is implemented |
| --- | --- |
| Geospatial intelligence | Himachal boundary, HydroRIVERS context, sampled elevation, historical GFD/DFO and SAR evidence, 2D/3D synchronized cell inspection |
| 3D explorer | Local-kilometre terrain geometry, labelled 2.5x visual elevation exaggeration, river context, camera controls, layer visibility, selected-cell details |
| Historical analysis | Date-aware replay, evidence categories, rainfall context, event limits, and explicit observational gaps |
| Research UX | Dark glass-like dashboard, risk-panel disclosure, trends, distribution, key insights, explainability, provenance, research centre, and downloads |
| Reproducibility | Route tests, functional regression tests, geospatial validation, browser-console report, performance profile, deployment guide |

## Architecture

```text
Historical evidence + sampled terrain + rainfall context
                 │
                 ├── provenance / quality / readiness audits
                 │
                 ├── Streamlit + Plotly visual layers
                 │       ├── Overview dashboard
                 │       ├── 2D map and 3D terrain explorer
                 │       ├── Event replay and satellite intelligence
                 │       └── Research, reports, and downloads
                 │
                 └── synthetic benchmark artifacts (clearly isolated)
```

## Quick start (Windows)

```powershell
Set-Location -LiteralPath 'C:\path\to\himalayan-flash-flood-intelligence-platform'
py -3.12 -m venv .venv
& '.\.venv\Scripts\Activate.ps1'
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m streamlit run app/streamlit_app.py --server.headless true --server.port 8501
```

Open [http://localhost:8501](http://localhost:8501).

Or use the packaged helper:

```powershell
& '.\scripts\run_dashboard.ps1' -Port 8501
```

## Public demo deployment

The GitHub repository is ready for Streamlit Community Cloud. Open [share.streamlit.io](https://share.streamlit.io/), sign in with GitHub, and create an app with these coordinates:

- Repository: `HarshRaj200AIML/himalayan-flash-flood-intelligence-platform`
- Branch: `main`
- Entrypoint: `app/streamlit_app.py`
- Python: `3.12`
- Secrets: none required

Community Cloud requires the owner to authorize its GitHub connection before it can deploy the repository. After deployment, add the generated app URL to this README and profile.

## Validation snapshot

| Check | Result |
| --- | --- |
| Route-level Streamlit AppTest | PASS — 13/13 routes |
| Functional regression suite | PASS — 63 checks; 2 documented benchmark warnings |
| Geospatial boundary check | PASS — 528/528 SAR and GFD cells inside supplied boundary |
| Selected-cell sync | PASS — Dashboard terrain → Explorer 2D |
| Browser console | PASS with one non-blocking Plotly Canvas2D advisory |
| Clean environment | PASS — requirements install, imports, `pip check`, and Streamlit health endpoint |
| Real-data ML readiness | **NO-GO** — retained deliberately |

Read the full [final readiness assessment](reports/FINAL_PROJECT_READINESS.md), [UI/UX audit](reports/FINAL_UI_UX_AUDIT.md), [geospatial report](reports/GEOSPATIAL_VALIDATION_REPORT.md), and [deployment guide](reports/DEPLOYMENT_GUIDE.md).

## Repository map

```text
app/            Streamlit application and intelligence-page components
src/floodrisk/  Data, feature, model, evaluation, and explainability modules
data/           Compact processed evidence plus public-demo map assets
models/         Synthetic benchmark pipeline and transparent evaluation outputs
reports/        Audits, research documentation, screenshots, and figures
scripts/        Reproducible build, validation, profiling, and test commands
docs/           Methodology, provenance, study-area, and viva documentation
```

## Reproducibility commands

```powershell
& '.\.venv\Scripts\python.exe' -m py_compile app/streamlit_app.py app/intelligence_pages.py
& '.\.venv\Scripts\python.exe' -m pip check
& '.\.venv\Scripts\python.exe' scripts/validate_geospatial.py
& '.\.venv\Scripts\python.exe' scripts/profile_dashboard.py
& '.\.venv\Scripts\python.exe' scripts/test_navigation.py
& '.\.venv\Scripts\python.exe' scripts/run_functional_tests.py
& '.\.venv\Scripts\python.exe' scripts/inspect_browser_console.py
```

## Data and ethics

- Raw downloadable archives, raster inputs, caches, personal credentials, and local backups are intentionally excluded from the public repository.
- Compact project-derived inputs needed for the portfolio demo are retained only with provenance documentation.
- See [data publication notes](data/PUBLIC_DATA_NOTICE.md), [data provenance](reports/DATA_PROVENANCE.md), and [additional event/control research](reports/ADDITIONAL_EVENT_AND_CONTROL_RESEARCH.md).
- Before operational use, collect independent extents and dry controls, define strict spatial/event-held-out validation, evaluate real models, validate live inputs, and complete hazard-governance review.

## For collaborators and employers

This project demonstrates practical work across geospatial analytics, scientific ML validation, data provenance, interactive visualisation, and product-quality engineering. I welcome feedback, research collaboration, and relevant data/ML/geospatial engineering opportunities through my GitHub profile.

## License

No public licence has been selected yet. Please contact the repository owner before reuse or redistribution.

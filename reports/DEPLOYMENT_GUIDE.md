# Deployment Guide

## Status: PASS for local Windows launch; WARN for public operational deployment

The local project was verified on Python 3.12.10. A fresh temporary environment successfully installed `requirements.txt`, passed `pip check`, imported the dashboard dependencies, and served a healthy Streamlit endpoint on port 8503.

## Windows setup

```powershell
Set-Location -LiteralPath 'C:\Users\manas\OneDrive\Documents\New project'
py -3.12 -m venv .venv
& '.\.venv\Scripts\Activate.ps1'
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m streamlit run app/streamlit_app.py --server.headless true --server.port 8501
```

Open `http://localhost:8501`.

## Public demo on Streamlit Community Cloud

The project is prepared for deployment from the public GitHub repository. Open [share.streamlit.io](https://share.streamlit.io/), sign in with GitHub, and authorize Streamlit to access the repository when prompted. In the workspace choose **Create app** and set:

| Field | Value |
| --- | --- |
| Repository | `HarshRaj200AIML/himalayan-flash-flood-intelligence-platform` |
| Branch | `main` |
| Entrypoint | `app/streamlit_app.py` |
| Python version | `3.12` |
| Secrets | Leave empty |

The repository includes `.streamlit/config.toml`, `requirements.txt`, and the data/model inputs needed by the app. A Community Cloud deployment is not complete until the workspace shows the app as running and its generated `streamlit.app` URL returns the dashboard. After deployment, add that URL to the repository and GitHub profile README.

Without activation:

```powershell
& '.\.venv\Scripts\python.exe' -m streamlit run app/streamlit_app.py --server.headless true --server.port 8501
```

The equivalent helper is:

```powershell
& '.\scripts\run_dashboard.ps1' -Port 8501
```

## Configuration and secrets

- `.streamlit/config.toml` has only non-sensitive server/client defaults and does not pin `address = "localhost"`, so a managed host can choose its own bind address.
- Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` only when a future acquisition integration genuinely needs credentials.
- `.streamlit/secrets.toml` is ignored by Git. Never commit Earthdata, Copernicus, API, or webhook credentials.
- No secret is required for the delivered local dashboard.

## Deployment safeguards

- Deploy only datasets and imagery that you are licensed to redistribute.
- Keep the Phase 4.7 real-data **NO-GO** notice, historical-evidence labels, and synthetic-benchmark labels intact.
- Do not configure public alerting, notification, or “live warning” language without validated live inputs, a real-model evaluation, and a governance review.
- Use HTTPS, a managed identity/secret store, access control, logging, and resource limits when moving beyond a local research deployment.

## Reproducibility checks

```powershell
& '.\.venv\Scripts\python.exe' -m py_compile app/streamlit_app.py app/intelligence_pages.py
& '.\.venv\Scripts\python.exe' -m pip check
& '.\.venv\Scripts\python.exe' scripts/validate_geospatial.py
& '.\.venv\Scripts\python.exe' scripts/profile_dashboard.py
& '.\.venv\Scripts\python.exe' scripts/test_navigation.py
& '.\.venv\Scripts\python.exe' scripts/run_functional_tests.py
```


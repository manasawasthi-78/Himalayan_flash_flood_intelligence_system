# Final Project Summary

The existing Streamlit Himalayan flood project now has a research-oriented intelligence dashboard with a 2D local boundary/river/evidence map, an existing interactive 3D sampled-terrain explorer, a historical rainfall-context replay, Sentinel-1 evidence metadata, a local report search with citations, and an evidence-summary PDF download.

The data audit found that real-data training is **NO-GO**. No real model was trained and no real-data evaluation metrics exist. The saved model and XAI artifacts are synthetic benchmark outputs only. Both 2023 SAR event verdicts remain Probable; the 2005 event is caveated. Missing detections are not verified negatives.

Feature status and test details are in `FEATURE_AVAILABILITY_MATRIX.md`, `DASHBOARD_TEST_REPORT.md` and `FINAL_QUALITY_AUDIT.md`. Start locally with:

```powershell
Set-Location -LiteralPath 'C:\Users\manas\OneDrive\Documents\New project'
& '.\.venv\Scripts\python.exe' -m streamlit run app/streamlit_app.py --server.headless true --server.port 8501
```

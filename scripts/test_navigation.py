"""Route-level Streamlit AppTest smoke test for the delivered platform."""
from __future__ import annotations

import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app" / "streamlit_app.py"
OUT = ROOT / "reports" / "navigation_test_results.json"
PAGES = [
    "Dashboard", "Prediction", "2D Map", "3D Explorer",
    "Historical Event Replay", "Satellite Intelligence", "Model Insights",
    "Explainability", "Data & Provenance", "Research", "Research Center",
    "Reports & Downloads", "Settings", "Data & File Management",
]


def main() -> None:
    app = AppTest.from_file(str(APP), default_timeout=120).run()
    results: list[dict] = []
    for page in PAGES:
        app.session_state["active_page"] = page
        if page == "3D Explorer":
            app.session_state["terrain_view"] = "3D terrain"
        app.run()
        results.append({
            "route": page,
            "status": "PASS" if not app.exception else "FAIL",
            "exceptions": [str(item) for item in app.exception],
            "plotly_charts": len(app.get("plotly_chart")),
            "downloads": len(app.get("download_button")),
        })
    payload = {
        "method": "One Streamlit AppTest session, switching the active_page state for every delivered route.",
        "results": results,
        "counts": {
            "PASS": sum(item["status"] == "PASS" for item in results),
            "FAIL": sum(item["status"] == "FAIL" for item in results),
        },
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))
    if payload["counts"]["FAIL"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

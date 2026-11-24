"""Profile Streamlit route rendering in the existing local environment.

The measurements are smoke-test timings from Streamlit AppTest, not browser paint
or network latency. They provide a reproducible laptop-oriented baseline.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import psutil
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app" / "streamlit_app.py"
OUT = ROOT / "reports" / "performance_profile.json"
PAGES = [
    "Dashboard", "2D Map", "3D Explorer", "Historical Event Replay",
    "Satellite Intelligence", "Reports & Downloads",
]


def memory_mib() -> float:
    return round(psutil.Process().memory_info().rss / (1024 * 1024), 1)


def main() -> None:
    started = time.perf_counter()
    before = memory_mib()
    app = AppTest.from_file(str(APP), default_timeout=120).run()
    initial_seconds = round(time.perf_counter() - started, 3)
    results = [{
        "route": "Initial dashboard",
        "seconds": initial_seconds,
        "plotly_charts": len(app.get("plotly_chart")),
        "exceptions": len(app.exception),
        "rss_mib": memory_mib(),
    }]
    for page in PAGES:
        began = time.perf_counter()
        app.session_state["active_page"] = page
        app.run()
        results.append({
            "route": page,
            "seconds": round(time.perf_counter() - began, 3),
            "plotly_charts": len(app.get("plotly_chart")),
            "exceptions": len(app.exception),
            "rss_mib": memory_mib(),
        })
    payload = {
        "method": "Streamlit AppTest in the existing virtual environment; cached route timings after first load.",
        "rss_before_mib": before,
        "results": results,
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()

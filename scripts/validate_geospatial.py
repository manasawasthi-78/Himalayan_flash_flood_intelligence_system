"""Read-only spatial validation for local project inputs and app selection state."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from matplotlib.path import Path as PolygonPath
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
BOUNDARY = ROOT / "data" / "raw" / "real" / "boundary" / "himachal_pradesh.geojson"
SAR = ROOT / "data" / "processed" / "third_event_dataset.csv"
GFD = ROOT / "data" / "processed" / "multi_event_dataset.csv"
APP = ROOT / "app" / "streamlit_app.py"
OUT = ROOT / "reports" / "geospatial_validation.json"


def geometry_rings(geometry: dict) -> list[list[list[float]]]:
    if geometry["type"] == "Polygon":
        return geometry["coordinates"]
    if geometry["type"] == "MultiPolygon":
        return [ring for polygon in geometry["coordinates"] for ring in polygon]
    raise ValueError(f"Unsupported boundary geometry: {geometry['type']}")


def input_summary(path: Path, polygon: list[PolygonPath]) -> dict:
    frame = pd.read_csv(path, low_memory=False).drop_duplicates("location_id")
    points = frame[["longitude", "latitude"]].to_numpy()
    contained = sum(any(ring.contains_point(point, radius=1e-9) for ring in polygon) for point in points)
    return {
        "file": path.relative_to(ROOT).as_posix(),
        "unique_cells": int(len(frame)),
        "inside_himachal_boundary": int(contained),
        "longitude_range": [float(frame.longitude.min()), float(frame.longitude.max())],
        "latitude_range": [float(frame.latitude.min()), float(frame.latitude.max())],
    }


def selection_check() -> dict:
    app = AppTest.from_file(str(APP), default_timeout=120).run()
    app.session_state["active_page"] = "Dashboard"
    app.session_state["terrain_view"] = "3D terrain"
    app.run()
    selected = str(app.session_state["selected_terrain_cell"])
    app.session_state["active_page"] = "3D Explorer"
    app.session_state["terrain_view"] = "2D cells"
    app.run()
    return {
        "selected_cell_dashboard": selected,
        "selected_cell_after_explorer_switch": str(app.session_state["selected_terrain_cell"]),
        "shared_selection_preserved": selected == str(app.session_state["selected_terrain_cell"]),
        "streamlit_exceptions": len(app.exception),
    }


def main() -> None:
    boundary = json.loads(BOUNDARY.read_text(encoding="utf-8"))
    geometry = boundary.get("geometry", boundary)
    polygon = [PolygonPath(ring) for ring in geometry_rings(geometry)]
    payload = {
        "boundary_geometry": geometry["type"],
        "sar": input_summary(SAR, polygon),
        "gfd": input_summary(GFD, polygon),
        "selection": selection_check(),
        "projection_note": "2D maps use Plotly geographic Mercator. 3D displays use local equirectangular kilometres around 77.2E, 31.7N for visual geometry; geographic longitude/latitude stay in the source data and hover content.",
        "terrain_note": "The 3D mesh is interpolated between sampled cell centres and uses a labelled 2.5x vertical display exaggeration. It is not a survey-grade DEM or hydraulic surface.",
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()

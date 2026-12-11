"""Active dataset context shared by the dashboard views.

The dashboard can display the project's original datasets or a read-only copy
of a stored upload. Nothing here writes to ``data/processed/``, trains a model
or produces a live flood probability: applied files are *display data* only and
the Phase 4.7 gate remains NO-GO.

Three slots are supported:

``tabular``  CSV/Excel measurements (rainfall, stations, elevations, evidence)
``geometry`` GeoJSON geometry drawn on the 2D map
``dem``      GeoTIFF elevation surface used by the 3D terrain view

State lives in ``st.session_state["dataset_context"]`` so switching datasets is
immediate and per-browser-session. Every apply/reset bumps ``version``; views
include it in Plotly keys so no previous dataset's figure is reused.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import file_manager as fm  # noqa: E402

CLEAN_DATASET = ROOT / "data" / "processed" / "flood_risk_clean.csv"
SAR_DATASET = ROOT / "data" / "processed" / "third_event_dataset.csv"
BOUNDARY = ROOT / "data" / "raw" / "real" / "boundary" / "himachal_pradesh.geojson"

DEFAULT_LABEL = "Original project dataset"

VALUE_CANDIDATES = ("cumulative_rainfall", "cumulative_rainfall_mm",
                    "rainfall", "rainfall_mm", "mean_rainfall",
                    "rainfall_intensity", "rainfall_intensity_mm_hr")
DATE_CANDIDATES = ("observation_date", "date", "datetime", "timestamp",
                   "event_date", "month")
GROUP_CANDIDATES = ("location_id", "location_name", "station", "site",
                    "district", "cell_id")
ELEVATION_CANDIDATES = ("elevation", "elevation_m", "dem_m", "altitude")
EVIDENCE_CANDIDATES = ("sar_label_confidence", "evidence_class",
                       "flood_within_window", "flood_label", "label")
LAT_CANDIDATES = ("latitude", "lat")
LON_CANDIDATES = ("longitude", "lon", "long")

GEOMETRY_TYPES = {"FeatureCollection", "Feature", "GeometryCollection", "Point",
                  "MultiPoint", "LineString", "MultiLineString", "Polygon",
                  "MultiPolygon"}


# --------------------------------------------------------------------------- #
# Session state
# --------------------------------------------------------------------------- #
def _state() -> dict[str, Any]:
    state = st.session_state.get("dataset_context")
    if not isinstance(state, dict):
        state = {"version": 0, "tabular": None, "geometry": None, "dem": None}
        st.session_state["dataset_context"] = state
    return state


def version() -> int:
    return int(_state().get("version", 0))


def _bump() -> None:
    _state()["version"] = version() + 1


def active_tabular() -> dict[str, Any] | None:
    return _state().get("tabular")


def active_geometry() -> dict[str, Any] | None:
    return _state().get("geometry")


def active_dem() -> dict[str, Any] | None:
    return _state().get("dem")


def reset() -> None:
    state = _state()
    state["tabular"] = None
    state["geometry"] = None
    state["dem"] = None
    for key in ("selected_terrain_cell", "dash_event", "sar_selected_date"):
        st.session_state.pop(key, None)
    _bump()


def is_original() -> bool:
    state = _state()
    return all(state.get(slot) is None for slot in ("tabular", "geometry", "dem"))


# --------------------------------------------------------------------------- #
# Column detection
# --------------------------------------------------------------------------- #
def _pick(columns: list[str], candidates: tuple[str, ...]) -> str | None:
    lowered = {str(column).lower(): column for column in columns}
    for candidate in candidates:
        if candidate in lowered:
            return lowered[candidate]
    for candidate in candidates:
        for low, original in lowered.items():
            if candidate in low:
                return original
    return None


def mapping_for(frame: pd.DataFrame) -> dict[str, str | None]:
    numeric = {column for column in frame.columns
               if pd.api.types.is_numeric_dtype(frame[column])}
    value = _pick(list(frame.columns), VALUE_CANDIDATES)
    if value not in numeric:
        value = next((column for column in frame.columns if column in numeric), None)
    return {
        "value": value,
        "date": _pick(list(frame.columns), DATE_CANDIDATES),
        "group": _pick(list(frame.columns), GROUP_CANDIDATES),
        "elevation": _pick(list(frame.columns), ELEVATION_CANDIDATES),
        "evidence": _pick(list(frame.columns), EVIDENCE_CANDIDATES),
        "latitude": _pick(list(frame.columns), LAT_CANDIDATES),
        "longitude": _pick(list(frame.columns), LON_CANDIDATES),
    }


def _normalise(frame: pd.DataFrame, mapping: dict[str, str | None],
               label: str) -> pd.DataFrame:
    """Return the standard dashboard columns: date, rainfall, cell, elevation..."""
    out = pd.DataFrame(index=frame.index)
    value_col = mapping.get("value")
    if value_col is None:
        raise ValueError("no numeric measurement column could be detected")
    out["rainfall"] = pd.to_numeric(frame[value_col], errors="coerce")

    date_col = mapping.get("date")
    if date_col:
        raw = frame[date_col]
        if pd.api.types.is_numeric_dtype(raw) and raw.dropna().between(1, 12).all():
            year_col = _pick(list(frame.columns), ("year",))
            year = pd.to_numeric(frame[year_col], errors="coerce").fillna(2024) \
                if year_col else pd.Series(2024, index=frame.index)
            out["date"] = pd.to_datetime(
                {"year": year.astype(int), "month": raw.fillna(1).astype(int), "day": 1},
                errors="coerce")
        else:
            out["date"] = pd.to_datetime(raw, errors="coerce")
            if out["date"].isna().all():
                out["date"] = raw.astype(str)
    else:
        out["date"] = pd.Series(range(len(frame)), index=frame.index)

    group_col = mapping.get("group")
    out["cell"] = (frame[group_col].astype(str) if group_col
                   else pd.Series("row " + (frame.index + 1).astype(str), index=frame.index))

    elev_col = mapping.get("elevation")
    out["elevation"] = (pd.to_numeric(frame[elev_col], errors="coerce")
                        if elev_col else np.nan)
    for key in ("latitude", "longitude"):
        column = mapping.get(key)
        out[key] = pd.to_numeric(frame[column], errors="coerce") if column else np.nan
    slope_col = _pick(list(frame.columns), ("slope", "slope_deg"))
    out["slope"] = pd.to_numeric(frame[slope_col], errors="coerce") if slope_col else np.nan
    river_col = _pick(list(frame.columns), ("river_distance", "river_proximity_m"))
    out["river_distance"] = (pd.to_numeric(frame[river_col], errors="coerce")
                             if river_col else np.nan)
    soil_col = _pick(list(frame.columns), ("soil_moisture_pct", "soil_moisture"))
    out["soil_moisture"] = (pd.to_numeric(frame[soil_col], errors="coerce")
                            if soil_col else np.nan)

    evidence_col = mapping.get("evidence")
    if evidence_col:
        if evidence_col == "flood_within_window":
            out["evidence"] = frame[evidence_col].map(
                lambda value: "Flood" if value == 1 else "No flood")
        else:
            out["evidence"] = frame[evidence_col].astype(str)
    else:
        out["evidence"] = None

    out["event_id"] = "upload"
    out["event_name"] = label
    out["source_label"] = label
    return out.dropna(subset=["rainfall"])


# --------------------------------------------------------------------------- #
# Project source
# --------------------------------------------------------------------------- #
def project_frame() -> pd.DataFrame | None:
    if not SAR_DATASET.exists():
        return None
    raw = pd.read_csv(SAR_DATASET)
    mapping = {column: column for column in raw.columns}
    mapping.update({
        "date": "observation_date", "value": "cumulative_rainfall",
        "group": "location_id", "elevation": "elevation",
        "evidence": "sar_label_confidence", "latitude": "latitude",
        "longitude": "longitude",
    })
    out = _normalise(raw, mapping, DEFAULT_LABEL)
    out["event_id"] = raw["event_id"].astype(str)
    out["event_name"] = raw["event_name"].astype(str)
    out["sar_new_water_fraction"] = pd.to_numeric(
        raw.get("sar_new_water_fraction"), errors="coerce")
    return out


def dashboard_source() -> dict[str, Any] | None:
    """Normalised frame plus provenance for the Dashboard page."""
    active = active_tabular()
    if active is not None:
        return {
            "frame": active["frame"],
            "label": active["label"],
            "origin": "upload",
            "mapping": active["mapping"],
            "is_project": False,
        }
    frame = project_frame()
    if frame is None:
        return None
    return {
        "frame": frame,
        "label": DEFAULT_LABEL,
        "origin": "project",
        "mapping": {"value": "cumulative_rainfall", "date": "observation_date",
                    "group": "location_id", "elevation": "elevation",
                    "evidence": "sar_label_confidence"},
        "is_project": True,
    }


# --------------------------------------------------------------------------- #
# Apply uploads
# --------------------------------------------------------------------------- #
def _read_table(path: Path, extension: str) -> pd.DataFrame:
    if extension == ".csv":
        return pd.read_csv(path)
    if extension in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    raise ValueError("only CSV or Excel files can drive the tabular dashboard")


def table_columns(record_id: str) -> dict[str, Any]:
    """Columns and auto-detected mapping for a stored table (header only)."""
    record = fm.get_file(record_id)
    if record is None:
        return {"columns": [], "numeric": [], "mapping": {}}
    path = fm.record_path(record)
    if path is None or not path.exists():
        return {"columns": [], "numeric": [], "mapping": {}}
    try:
        if str(record.get("extension")) == ".csv":
            raw = pd.read_csv(path, nrows=8)
        else:
            raw = pd.read_excel(path)
            raw = raw.head(8)
    except Exception:  # noqa: BLE001
        return {"columns": [], "numeric": [], "mapping": {}}
    numeric = [str(column) for column in raw.columns
               if pd.api.types.is_numeric_dtype(raw[column])]
    return {"columns": [str(column) for column in raw.columns],
            "numeric": numeric, "mapping": mapping_for(raw)}


def apply_tabular(record_id: str, value_col: str | None = None,
                  date_col: str | None = None,
                  group_col: str | None = None) -> dict[str, Any]:
    record = fm.get_file(record_id)
    if record is None:
        return {"status": "error", "detail": "that upload no longer exists"}
    path = fm.record_path(record)
    if path is None or not path.exists():
        return {"status": "error", "detail": "the stored file is missing from disk"}
    try:
        raw = _read_table(path, str(record.get("extension", "")))
    except Exception as exc:  # noqa: BLE001 - surface a readable message
        return {"status": "error", "detail": f"could not read the table: {exc}"}
    if len(raw) < 2:
        return {"status": "error", "detail": "the table needs at least two rows"}
    mapping = mapping_for(raw)
    if value_col and value_col in raw.columns:
        mapping["value"] = value_col
    if date_col and date_col in raw.columns:
        mapping["date"] = date_col
    if group_col and group_col in raw.columns:
        mapping["group"] = group_col
    if mapping["value"] is None:
        return {"status": "error",
                "detail": "no numeric measurement column was found in this table"}
    try:
        normalised = _normalise(raw, mapping, str(record.get("original_name")))
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "detail": f"could not map the columns: {exc}"}
    if normalised.empty:
        return {"status": "error",
                "detail": "no row has a usable value in the measurement column"}
    state = _state()
    state["tabular"] = {
        "label": str(record.get("original_name")),
        "record_id": record_id,
        "origin": "upload",
        "raw_rows": int(len(raw)),
        "frame": normalised,
        "mapping": mapping,
        "columns": [str(column) for column in raw.columns],
    }
    _bump()
    return {"status": "applied", "detail": f"applied {record.get('original_name')}",
            "label": str(record.get("original_name")),
            "rows": int(len(normalised))}


def _geometry_bounds(value: Any) -> list[float] | None:
    points: list[tuple[float, float]] = []

    def walk(node: Any) -> None:
        if isinstance(node, (list, tuple)):
            if (len(node) >= 2 and isinstance(node[0], (int, float))
                    and isinstance(node[1], (int, float))):
                points.append((float(node[0]), float(node[1])))
            else:
                for item in node:
                    walk(item)

    if isinstance(value, dict):
        if "geometry" in value:
            walk(value["geometry"].get("coordinates"))
        elif "features" in value:
            for feature in value.get("features", []):
                walk(feature.get("geometry", {}).get("coordinates"))
        elif "geometries" in value:
            for part in value.get("geometries", []):
                walk(part.get("coordinates"))
        else:
            walk(value.get("coordinates"))
    if not points:
        return None
    lons = [point[0] for point in points]
    lats = [point[1] for point in points]
    return [min(lons), min(lats), max(lons), max(lats)]


def apply_geometry(record_id: str) -> dict[str, Any]:
    record = fm.get_file(record_id)
    if record is None:
        return {"status": "error", "detail": "that upload no longer exists"}
    path = fm.record_path(record)
    if path is None or not path.exists():
        return {"status": "error", "detail": "the stored file is missing from disk"}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "detail": f"could not parse GeoJSON: {exc}"}
    kind = payload.get("type") if isinstance(payload, dict) else None
    if kind not in GEOMETRY_TYPES:
        return {"status": "error",
                "detail": "JSON does not contain a GeoJSON geometry or FeatureCollection"}
    bounds = _geometry_bounds(payload)
    if bounds is None:
        return {"status": "error", "detail": "the GeoJSON has no coordinate pairs"}
    features = (len(payload.get("features", []))
                if kind == "FeatureCollection" else 1)
    state = _state()
    state["geometry"] = {
        "label": str(record.get("original_name")),
        "record_id": record_id,
        "payload": payload,
        "bounds": bounds,
        "features": int(features),
        "kind": kind,
    }
    _bump()
    return {"status": "applied", "detail": f"applied {record.get('original_name')}",
            "features": int(features), "bounds": bounds}


def apply_dem(record_id: str) -> dict[str, Any]:
    record = fm.get_file(record_id)
    if record is None:
        return {"status": "error", "detail": "that upload no longer exists"}
    path = fm.record_path(record)
    if path is None or not path.exists():
        return {"status": "error", "detail": "the stored file is missing from disk"}
    try:
        import rasterio
        from rasterio.warp import transform_bounds
    except Exception:  # noqa: BLE001
        return {"status": "error", "detail": "the 'rasterio' package is not installed"}
    try:
        with rasterio.open(path) as source:
            height, width = source.height, source.width
            scale = max(1, int(math.ceil(max(height, width) / 120)))
            out_height = max(2, height // scale)
            out_width = max(2, width // scale)
            band = source.read(1, out_shape=(out_height, out_width), masked=True)
            array = np.asarray(band.filled(np.nan), dtype=float)
            if source.nodata is not None:
                array = np.where(array == float(source.nodata), np.nan, array)
            bounds = source.bounds
            if source.crs and str(source.crs).upper() != "EPSG:4326":
                bounds = transform_bounds(source.crs, "EPSG:4326", *bounds)
            bounds = [float(value) for value in bounds]
            crs = str(source.crs) if source.crs else "unknown"
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "detail": f"could not read the GeoTIFF: {exc}"}
    finite = array[np.isfinite(array)]
    if finite.size == 0:
        return {"status": "error", "detail": "the raster band contains no numeric values"}
    if float(finite.max()) == float(finite.min()):
        return {"status": "error", "detail": "the raster has a constant elevation; no surface"}
    state = _state()
    state["dem"] = {
        "label": str(record.get("original_name")),
        "record_id": record_id,
        "array": array,
        "bounds": bounds,
        "crs": crs,
        "shape": [int(array.shape[1]), int(array.shape[0])],
        "min": float(finite.min()),
        "max": float(finite.max()),
    }
    _bump()
    return {"status": "applied", "detail": f"applied {record.get('original_name')}",
            "shape": [int(array.shape[1]), int(array.shape[0])],
            "min": float(finite.min()), "max": float(finite.max())}


# --------------------------------------------------------------------------- #
# GeoJSON drawing helpers
# --------------------------------------------------------------------------- #
def geometry_traces(payload: dict[str, Any], *, name: str = "Uploaded geometry",
                    colour: str = "#e0b761") -> list[Any]:
    """Build Scattergeo traces for points, lines and polygon rings."""
    import plotly.graph_objects as go

    polygons: list[list[list[float]]] = []
    lines: list[list[list[float]]] = []
    points: list[tuple[float, float]] = []

    def add_geometry(geometry: dict[str, Any] | None) -> None:
        if not isinstance(geometry, dict):
            return
        kind = geometry.get("type")
        coords = geometry.get("coordinates")
        if kind == "GeometryCollection":
            for part in geometry.get("geometries", []):
                add_geometry(part)
        elif kind == "Polygon":
            for ring in coords or []:
                polygons.append(ring)
        elif kind == "MultiPolygon":
            for polygon in coords or []:
                for ring in polygon:
                    polygons.append(ring)
        elif kind == "LineString":
            lines.append(coords or [])
        elif kind == "MultiLineString":
            lines.extend(coords or [])
        elif kind == "Point":
            if coords:
                points.append((float(coords[0]), float(coords[1])))
        elif kind == "MultiPoint":
            for point in coords or []:
                points.append((float(point[0]), float(point[1])))

    if payload.get("type") == "FeatureCollection":
        for feature in payload.get("features", []):
            add_geometry(feature.get("geometry"))
    elif payload.get("type") == "Feature":
        add_geometry(payload.get("geometry"))
    else:
        add_geometry(payload)

    traces: list[Any] = []
    for index, ring in enumerate(polygons):
        lon = [float(point[0]) for point in ring]
        lat = [float(point[1]) for point in ring]
        traces.append(go.Scattergeo(
            lon=lon, lat=lat, mode="lines", fill="toself",
            fillcolor="rgba(224,183,97,.16)",
            line=dict(color=colour, width=2),
            name=name if index == 0 else None, showlegend=index == 0,
            hovertemplate="Uploaded polygon<extra></extra>"))
    for index, line in enumerate(lines):
        traces.append(go.Scattergeo(
            lon=[float(point[0]) for point in line],
            lat=[float(point[1]) for point in line],
            mode="lines", line=dict(color=colour, width=2.5),
            name=name if index == 0 else None, showlegend=index == 0,
            hovertemplate="Uploaded line<extra></extra>"))
    if points:
        traces.append(go.Scattergeo(
            lon=[point[0] for point in points], lat=[point[1] for point in points],
            mode="markers", marker=dict(size=9, color=colour,
                                        line=dict(color="#fff3d0", width=1)),
            name=name, hovertemplate="Uploaded point<extra></extra>"))
    return traces

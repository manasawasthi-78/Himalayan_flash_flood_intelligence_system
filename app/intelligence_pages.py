"""Data-backed intelligence pages for the existing Streamlit application."""
from __future__ import annotations

import io
import json
import math
import pickle
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
SAR = ROOT / "data/processed/third_event_dataset.csv"
GFD = ROOT / "data/processed/multi_event_dataset.csv"
META = ROOT / "data/processed/third_event_meta.json"
BOUNDARY = ROOT / "data/raw/real/boundary/himachal_pradesh.geojson"
RIVERS = ROOT / "data/raw/real/_cache/hp_rivers.pkl"
COLORS = {"Confirmed": "#4ce0b5", "Probable": "#ff687b", "Uncertain": "#ffbf55",
          "Rejected": "#647b90", "Verified positive (GFD)": "#ff687b",
          "Raw-only GFD evidence": "#ffbf55", "No mapped detection": "#647b90",
          "Outside event window": "#334b60", "Other / unresolved": "#9baec0"}


@st.cache_data(show_spinner=False)
def load_sar() -> pd.DataFrame | None:
    return pd.read_csv(SAR) if SAR.exists() else None


@st.cache_data(show_spinner=False)
def load_gfd() -> pd.DataFrame | None:
    return pd.read_csv(GFD, low_memory=False) if GFD.exists() else None


@st.cache_data(show_spinner=False)
def load_meta() -> dict[str, Any]:
    return json.loads(META.read_text(encoding="utf-8")) if META.exists() else {}


@st.cache_data(show_spinner=False)
def load_boundary() -> dict[str, Any] | None:
    if not BOUNDARY.exists():
        return None
    value = json.loads(BOUNDARY.read_text(encoding="utf-8"))
    return value.get("geometry", value)


@st.cache_resource(show_spinner="Loading cached HydroRIVERS network…")
def load_rivers() -> list[dict[str, Any]]:
    if not RIVERS.exists():
        return []
    with RIVERS.open("rb") as stream:
        value = pickle.load(stream)
    return value if isinstance(value, list) else []


@st.cache_data(show_spinner=False)
def river_plot_paths(min_order: int = 2, maximum_lines: int = 2600) -> tuple[list[float | None], list[float | None]]:
    """Return a bounded, reusable set of river coordinates for map rendering."""
    network = load_rivers()
    candidates = [row for row in network if int(row.get("order", 1)) >= min_order] or network
    stride = max(1, len(candidates) // maximum_lines)
    lon: list[float | None] = []
    lat: list[float | None] = []
    for river in candidates[::stride]:
        points = river.get("points", [])
        if len(points) < 2:
            continue
        lon.extend(float(point[0]) for point in points)
        lat.extend(float(point[1]) for point in points)
        lon.append(None)
        lat.append(None)
    return lon, lat


def local_xy_km(longitude: Any, latitude: Any,
                reference_lon: float = 77.2, reference_lat: float = 31.7) -> tuple[Any, Any]:
    """Local equirectangular display coordinates; preserves geographic source values."""
    return ((longitude - reference_lon) * 111.32 * math.cos(math.radians(reference_lat)),
            (latitude - reference_lat) * 110.57)


def event_options(source: str) -> pd.DataFrame:
    data = load_sar() if source.startswith("Sentinel") else load_gfd()
    if data is None or data.empty:
        return pd.DataFrame(columns=["event_id", "event_name"])
    return data[["event_id", "event_name"]].drop_duplicates().sort_values("event_id")


def event_frame(source: str, event_id: str) -> pd.DataFrame:
    data = load_sar() if source.startswith("Sentinel") else load_gfd()
    if data is None:
        return pd.DataFrame()
    data = data.loc[data.event_id.astype(str) == str(event_id)].copy()
    data["observation_date"] = data.observation_date.astype(str)
    if source.startswith("Sentinel"):
        data["evidence_class"] = data.sar_label_confidence.fillna("Other / unresolved")
    else:
        def evidence(row: pd.Series) -> str:
            if row.get("verified_flood_label", 0) == 1:
                return "Verified positive (GFD)"
            if row.get("raw_flood_label", 0) == 1:
                return "Raw-only GFD evidence"
            if row.get("label_status") == "outside_event_window":
                return "Outside event window"
            if row.get("label_status") == "no_detection":
                return "No mapped detection"
            return "Other / unresolved"
        data["evidence_class"] = data.apply(evidence, axis=1)
    return data


def event_cells(data: pd.DataFrame, date: str) -> pd.DataFrame:
    rows = data.loc[data.observation_date == str(date)].copy()
    if rows.empty:
        return pd.DataFrame()
    priority = {"Rejected": 0, "Uncertain": 1, "Probable": 2, "Confirmed": 3,
                "No mapped detection": 0, "Outside event window": 0,
                "Raw-only GFD evidence": 1, "Verified positive (GFD)": 2}
    rows["_rank"] = rows.evidence_class.map(priority).fillna(0)
    fields = {"latitude": ("latitude", "mean"), "longitude": ("longitude", "mean"),
              "elevation": ("elevation", "mean"), "river_distance": ("river_distance", "mean"),
              "cumulative_rainfall": ("cumulative_rainfall", "mean"),
              "evidence_class": ("evidence_class", "last")}
    if "slope" in rows:
        fields["slope"] = ("slope", "mean")
    if "slope_deg" in rows:
        fields["slope"] = ("slope_deg", "mean")
    if "sar_new_water_fraction" in rows:
        fields["sar_new_water_fraction"] = ("sar_new_water_fraction", "max")
    return rows.sort_values("_rank").groupby("location_id", as_index=False).agg(
        **{name: spec for name, spec in fields.items()})


def _rings(geometry: dict[str, Any] | None) -> list[list[list[float]]]:
    if not geometry:
        return []
    kind, coords = geometry.get("type"), geometry.get("coordinates", [])
    if kind == "Polygon":
        return coords
    if kind == "MultiPolygon":
        return [ring for polygon in coords for ring in polygon]
    if kind == "GeometryCollection":
        return [ring for part in geometry.get("geometries", []) for ring in _rings(part)]
    return []


def _add_rivers(fig: go.Figure) -> None:
    lon, lat = river_plot_paths()
    if lon:
        fig.add_trace(go.Scattergeo(lon=lon, lat=lat, mode="lines",
            name="HydroRIVERS v10", line=dict(color="rgba(47,178,220,.65)", width=.65),
            hoverinfo="skip"))


def _add_boundary(fig: go.Figure) -> None:
    lon: list[float | None] = []
    lat: list[float | None] = []
    for ring in _rings(load_boundary()):
        lon.extend(float(point[0]) for point in ring)
        lat.extend(float(point[1]) for point in ring)
        lon.append(None)
        lat.append(None)
    if lon:
        fig.add_trace(go.Scattergeo(lon=lon, lat=lat, mode="lines",
            name="Himachal Pradesh boundary", line=dict(color="#55d8ed", width=1.4),
            hoverinfo="skip"))


def _map(cells: pd.DataFrame, boundary: bool, rivers: bool, evidence: bool,
         elevation: bool, key: str):
    import dataset_context
    geometry = dataset_context.active_geometry()
    fig = go.Figure()
    if rivers:
        _add_rivers(fig)
    if boundary:
        _add_boundary(fig)
    if not cells.empty and elevation:
        fig.add_trace(go.Scattergeo(lon=cells.longitude, lat=cells.latitude, mode="markers",
            name="Sampled terrain cells",
            marker=dict(size=6, color=cells.elevation, coloraxis="coloraxis", opacity=.85),
            customdata=cells[["location_id", "elevation", "cumulative_rainfall",
                              "river_distance", "evidence_class"]].to_numpy(),
            hovertemplate=("%{customdata[0]}<br>Elevation %{customdata[1]:.0f} m"
                "<br>Rainfall %{customdata[2]:.1f} mm<br>River %{customdata[3]:.2f} km"
                "<br>Evidence %{customdata[4]}<extra></extra>")))
        fig.update_layout(coloraxis=dict(colorscale=[[0, "#17384d"], [.35, "#176b84"],
            [.7, "#40b8bf"], [1, "#e2e7bf"]],
            colorbar=dict(title="Elevation<br>m", tickfont=dict(color="#b8cede"))))
    if not cells.empty and evidence:
        positives = cells.loc[cells.evidence_class.isin(
            ["Probable", "Confirmed", "Verified positive (GFD)", "Raw-only GFD evidence"])]
        if not positives.empty:
            fig.add_trace(go.Scattergeo(lon=positives.longitude, lat=positives.latitude,
                mode="markers", name="Positive / probable evidence",
                marker=dict(size=10, color="#ff687b", line=dict(color="#ffe3e7", width=.8)),
                customdata=positives[["location_id", "evidence_class", "elevation",
                                     "cumulative_rainfall", "river_distance"]].to_numpy(),
                hovertemplate=("%{customdata[0]} · %{customdata[1]}<br>Elevation %{customdata[2]:.0f} m"
                    "<br>Rain %{customdata[3]:.1f} mm<br>River %{customdata[4]:.2f} km<extra></extra>")))
    fig.update_geos(projection_type="mercator", showland=True, landcolor="#091522",
        showocean=True, oceancolor="#07111f", bgcolor="#091522", showcoastlines=False,
        center=dict(lat=31.7, lon=77.2), lataxis_range=[29.6, 33.5],
        lonaxis_range=[75.2, 79.4], lataxis_gridcolor="#20384a", lonaxis_gridcolor="#20384a")
    if geometry:
        for trace in dataset_context.geometry_traces(
                geometry["payload"], name=f"Uploaded geometry · {geometry['label']}"):
            fig.add_trace(trace)
        lon_min, lat_min, lon_max, lat_max = geometry["bounds"]
        pad_lon = max(.12, (lon_max - lon_min) * .25)
        pad_lat = max(.12, (lat_max - lat_min) * .25)
        fig.update_geos(
            center=dict(lat=(lat_min + lat_max) / 2, lon=(lon_min + lon_max) / 2),
            lataxis_range=[lat_min - pad_lat, lat_max + pad_lat],
            lonaxis_range=[lon_min - pad_lon, lon_max + pad_lon])
    fig.update_layout(height=570, margin=dict(l=5, r=10, t=10, b=8),
        paper_bgcolor="#091522", plot_bgcolor="#091522", font=dict(color="#c4d6e5", size=11),
        legend=dict(orientation="h", y=-.04, font=dict(size=9), bgcolor="rgba(7,17,31,.75)"),
        clickmode="event+select", uirevision=key)
    try:
        return st.plotly_chart(fig, width="stretch", key=key, config={"scrollZoom": True},
                               on_select="rerun", selection_mode="points")
    except TypeError:
        return st.plotly_chart(fig, width="stretch", key=key, config={"scrollZoom": True})


def _clicked(result: Any) -> str | None:
    try:
        points = result.selection.points
    except (AttributeError, TypeError):
        return None
    if not points:
        return None
    value = points[0].get("customdata")
    return str(value[0]) if isinstance(value, (list, tuple)) and value else str(value)


def render_map() -> None:
    st.markdown('<div class="hero"><h1>Himachal Pradesh · 2D Intelligence Map</h1><p>Local boundary, HydroRIVERS, sampled terrain and historical event evidence.</p><div><span class="tag">local data</span><span class="tag">historical only</span></div></div>', unsafe_allow_html=True)
    source = st.radio("Evidence source", ["Sentinel-1 (2023)", "GFD / DFO historical"],
                      horizontal=True, key="intel_map_source")
    options = event_options(source)
    if options.empty:
        st.warning("The selected event table is not available locally."); return
    c1, c2, c3 = st.columns([1.2, 1.2, 1.4])
    event_id = c1.selectbox("Historical event", options.event_id.tolist(),
        format_func=lambda v: options.loc[options.event_id == v, "event_name"].iloc[0],
        key="intel_map_event")
    event = event_frame(source, event_id)
    dates = sorted(event.observation_date.dropna().unique().tolist())
    if not dates:
        st.info("No observation dates exist for this event."); return
    date = c2.select_slider("Historical data date", dates, key="intel_map_date")
    c3.caption("Stored historical date; this is not a live date.")
    control = st.columns(4)
    show_boundary = control[0].checkbox("State boundary", True, key="intel_boundary")
    show_rivers = control[1].checkbox("River network", True, key="intel_rivers")
    show_evidence = control[2].checkbox("Flood evidence", True, key="intel_evidence")
    show_elevation = control[3].checkbox("Elevation cells", True, key="intel_elevation")
    cells = event_cells(event, date)
    map_col, info_col = st.columns([2.2, 1], gap="small")
    with map_col:
        st.caption("Click a cell to inspect. Cell color represents sampled elevation; red markers are positive/probable evidence.")
        import dataset_context
        geometry = dataset_context.active_geometry()
        if geometry:
            st.caption(f"Active map geometry: **{geometry['label']}** · "
                       f"{geometry['features']} feature(s) · bounds "
                       f"{geometry['bounds'][0]:.2f}, {geometry['bounds'][1]:.2f} → "
                       f"{geometry['bounds'][2]:.2f}, {geometry['bounds'][3]:.2f}. "
                       "Drawn from the uploaded GeoJSON file, not the project boundary.")
        result = _map(cells, show_boundary, show_rivers, show_evidence, show_elevation, "intel_2d_map")
        clicked = _clicked(result)
        if clicked in cells.location_id.astype(str).values:
            st.session_state["selected_terrain_cell"] = clicked
    with info_col:
        ids = cells.location_id.astype(str).tolist()
        current = str(st.session_state.get("selected_terrain_cell", ids[0]))
        if current not in ids: current = ids[0]
        selected = st.selectbox("Selected map cell", ids, index=ids.index(current), key="selected_terrain_cell")
        row = cells.loc[cells.location_id.astype(str) == selected].iloc[0]
        st.markdown("#### Cell inspection")
        st.metric("Sampled elevation", f"{row.elevation:.0f} m")
        st.metric("River distance", f"{row.river_distance:.2f} km")
        st.metric("Historical rainfall", f"{row.cumulative_rainfall:.1f} mm")
        st.write(f"Evidence class: **{row.evidence_class}**")
        st.caption("A missing mapped detection is not a verified dry label.")
    st.markdown("#### Compare two sampled locations")
    ids = cells.location_id.astype(str).tolist()
    a, b = st.columns(2)
    cell_a = a.selectbox("Location A", ids, key="compare_cell_a")
    cell_b = b.selectbox("Location B", ids, index=min(1, len(ids)-1), key="compare_cell_b")
    compare = cells.set_index(cells.location_id.astype(str)).loc[[cell_a, cell_b]]
    chart = go.Figure()
    for field, label in [("elevation", "Elevation (m)"), ("cumulative_rainfall", "Rainfall (mm)"), ("river_distance", "River distance (km)")]:
        vals = compare[field].astype(float).tolist(); scale = max(max(vals), 1.0)
        chart.add_trace(go.Bar(name=label, x=[cell_a, cell_b], y=[v/scale for v in vals], customdata=vals,
            hovertemplate=f"{label}: %{{customdata:.2f}}<extra></extra>"))
    chart.update_layout(barmode="group", height=240, margin=dict(l=4,r=4,t=8,b=4),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        yaxis=dict(title="Within-feature scaled value", showticklabels=False),
        legend=dict(orientation="h", y=1.1, font=dict(size=9)))
    st.plotly_chart(chart, width="stretch", key="location_compare_chart")
    arow = cells.loc[cells.location_id.astype(str) == cell_a].iloc[0]
    brow = cells.loc[cells.location_id.astype(str) == cell_b].iloc[0]
    mean_lat = (float(arow.latitude) + float(brow.latitude)) / 2
    dx = (cells.longitude.astype(float) - float(arow.longitude)) * 111.32 * math.cos(math.radians(mean_lat))
    dy = (cells.latitude.astype(float) - float(arow.latitude)) * 111.32
    vx = (float(brow.longitude) - float(arow.longitude)) * 111.32 * math.cos(math.radians(mean_lat))
    vy = (float(brow.latitude) - float(arow.latitude)) * 111.32
    length2 = vx * vx + vy * vy
    if length2 > 0:
        along = (dx * vx + dy * vy) / length2
        cross_km = (dx * vy - dy * vx).abs() / (length2 ** .5)
        profile = cells.loc[(along >= 0) & (along <= 1) & (cross_km <= 9)].copy()
        profile["distance_km"] = along.loc[profile.index] * (length2 ** .5)
        if len(profile) >= 2:
            st.markdown("#### Sampled terrain profile between selected cells")
            profile_fig = go.Figure(go.Scatter(x=profile.distance_km, y=profile.elevation,
                mode="lines+markers", text=profile.location_id,
                hovertemplate="%{text}<br>Along-line distance %{x:.1f} km<br>Elevation %{y:.0f} m<extra></extra>",
                line=dict(color="#3bc4e8", width=2), marker=dict(size=6, color="#7de6f1")))
            profile_fig.update_layout(height=260, xaxis_title="Distance along straight transect (km)",
                yaxis_title="Sampled elevation (m)", margin=dict(l=8,r=8,t=8,b=8),
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                xaxis=dict(gridcolor="#1c354b"), yaxis=dict(gridcolor="#1c354b"))
            st.plotly_chart(profile_fig, width="stretch", key="sampled_elevation_profile")
            st.caption("Straight-line profile through available terrain cells; this is not a river channel profile.")
    st.caption("Descriptive comparison of sampled cells. District boundaries, a settlement inventory and a validated model-risk layer are not bundled.")


def render_replay() -> None:
    st.markdown('<div class="hero"><h1>Historical Event Replay</h1><p>Step through stored rainfall alongside the event-level Sentinel-1 evidence footprint.</p><div><span class="tag">2023 archive</span><span class="tag">no live forecast</span></div></div>', unsafe_allow_html=True)
    options = event_options("Sentinel-1 (2023)")
    if options.empty: st.warning("Sentinel-1 event rows are unavailable."); return
    event_id = st.selectbox("Historical event", options.event_id.tolist(),
        format_func=lambda v: options.loc[options.event_id == v, "event_name"].iloc[0], key="replay_event")
    event = event_frame("Sentinel-1 (2023)", event_id); dates = sorted(event.observation_date.unique().tolist())
    if st.session_state.get("replay_date") not in dates: st.session_state["replay_date"] = dates[0]
    bcol, dcol = st.columns([.6, 2])
    if bcol.button("Next observation day", key="replay_next"):
        st.session_state["replay_date"] = dates[(dates.index(st.session_state["replay_date"])+1) % len(dates)]
    chosen = dcol.select_slider("ERA5-Land historical date", dates, key="replay_date")
    series = event.groupby("observation_date", as_index=False).agg(mean_rainfall=("cumulative_rainfall", "mean"))
    series["observation_date"] = pd.to_datetime(series.observation_date)
    fig = go.Figure(go.Scatter(x=series.observation_date, y=series.mean_rainfall, mode="lines+markers",
        name="Mean cell rainfall", line=dict(color="#45c8ed", width=2), marker=dict(size=6)))
    fig.add_vline(x=pd.Timestamp(chosen), line_color="#ffb84d", line_dash="dash", annotation_text="selected stored date")
    info = load_meta(); item = next((x for x in info.get("events", []) if x.get("event_id") == event_id), {})
    acquired = sorted({str(g.get("datetime", ""))[:10] for g in item.get("event_granules", []) if g.get("datetime")})
    for day in acquired: fig.add_vline(x=pd.Timestamp(day), line_color="#ff687b", opacity=.45)
    fig.update_layout(height=300, margin=dict(l=8,r=10,t=20,b=8), xaxis_title="Historical date",
        yaxis_title="Mean cumulative rainfall (mm)", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(gridcolor="#1c354b"), yaxis=dict(gridcolor="#1c354b"))
    st.plotly_chart(fig, width="stretch", key="replay_rainfall")
    spread = float(series.mean_rainfall.std(ddof=0))
    series["event_window_z"] = (series.mean_rainfall - series.mean_rainfall.mean()) / spread if spread else 0.0
    anomaly = go.Figure(go.Scatter(x=series.observation_date, y=series.event_window_z,
        mode="lines+markers", name="Event-window relative anomaly",
        line=dict(color="#50d9bb", width=2), marker=dict(size=6)))
    anomaly.add_hline(y=0, line_color="#60788e", line_dash="dot")
    anomaly.add_vline(x=pd.Timestamp(chosen), line_color="#ffb84d", line_dash="dash")
    anomaly.update_layout(height=230, title="Rainfall variability within this event window",
        xaxis_title="Historical date", yaxis_title="Event-window z-score",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(gridcolor="#1c354b"), yaxis=dict(gridcolor="#1c354b"))
    st.plotly_chart(anomaly, width="stretch", key="replay_anomaly")
    cells = event_cells(event, chosen); day_rows = event.loc[event.observation_date == chosen]
    m1,m2,m3 = st.columns(3)
    m1.metric("Stored cell rainfall mean", f"{day_rows.cumulative_rainfall.mean():.1f} mm")
    m2.metric("Probable/confirmed event cells", f"{cells.evidence_class.isin(['Probable','Confirmed']).sum():,}")
    m3.metric("SAR acquisition dates in metadata", f"{len(acquired)}")
    result = _map(cells, True, True, True, True, "replay_event_map")
    clicked = _clicked(result)
    if clicked in cells.location_id.astype(str).values: st.session_state["selected_terrain_cell"] = clicked
    st.warning("Each cell’s SAR confidence is an event-level class repeated across the stored dates. The slider changes the ERA5-Land rainfall context, not date-specific SAR detections. Red lines mark acquisition dates in project metadata.")
    st.caption("The anomaly is standardized only against the short selected event window (15 stored dates), not a climatological baseline or an operational alert threshold.")


def render_satellite() -> None:
    st.markdown('<div class="hero"><h1>Satellite Intelligence</h1><p>Local Sentinel-1 derived evidence, acquisition metadata and coverage limits.</p><div><span class="tag">Sentinel-1 RTC evidence</span><span class="tag">historical archive</span></div></div>', unsafe_allow_html=True)
    events = load_meta().get("events", [])
    if not events: st.warning("Sentinel-1 metadata is unavailable."); return
    rows = [{"Event":e.get("event_id"), "Verdict":e.get("accepted_verdict", "Unavailable"),
        "Event coverage":f"{e.get('grid_coverage_event_pct',0):.1f}%", "Reference coverage":f"{e.get('grid_coverage_reference_pct',0):.1f}%",
        "Valid mask":f"{e.get('valid_mask_pct',0):.1f}%", "New-water pixels":int(e.get("new_water_pixels",0)),
        "Granules":len(e.get("event_granules", []))} for e in events]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    chosen = st.selectbox("Event evidence", [e["event_id"] for e in events], key="satellite_event")
    item = next(e for e in events if e["event_id"] == chosen)
    a,b,c,d = st.columns(4)
    a.metric("Event-window coverage", f"{item.get('grid_coverage_event_pct',0):.1f}%")
    b.metric("Valid analysis mask", f"{item.get('valid_mask_pct',0):.1f}%")
    c.metric("New-water pixels", f"{item.get('new_water_pixels',0):,}")
    d.metric("Event granules", f"{len(item.get('event_granules', []))}")
    counts = item.get("confidence_counts", {})
    if counts:
        fig = go.Figure(go.Bar(x=list(counts), y=[counts[k] for k in counts],
            marker_color=[COLORS.get(k, "#7b8fa2") for k in counts], hovertemplate="%{x}: %{y} cells<extra></extra>"))
        fig.update_layout(height=280, title="Event-level SAR label classes", yaxis_title="Sampled cells",
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, width="stretch")
    granules = item.get("event_granules", [])
    if granules:
        st.markdown("#### Acquisition inventory")
        st.dataframe(pd.DataFrame([{"Acquired (UTC)":g.get("datetime"), "Relative orbit":g.get("relative_orbit"), "CRS":g.get("crs"), "Granule identifier":g.get("id")} for g in granules]), hide_index=True, width="stretch", height=280)
    st.warning("Before/after raster viewing is unavailable: local outputs provide derived event-cell evidence and metadata, not a paired RTC image set. The chart is not imagery or a date-wise change animation.")
    st.caption("Reference and event composites use matched orbits. Both 2023 SAR event verdicts remain Probable; an independent second extent product is absent.")


def render_provenance() -> None:
    st.markdown('<div class="hero"><h1>Data &amp; Provenance</h1><p>Local source inventory, observation windows and data-quality limitations.</p><div><span class="tag">local files</span><span class="tag">no live feeds</span></div></div>', unsafe_allow_html=True)
    rows = [("Global Flood Database / DFO", "GFD files and processed event tables", "2005 is caveated; 2007 is a multi-day extent."),
        ("Sentinel-1 RTC", "third_event_dataset.csv and Phase 4.6 metadata", "Two event-level Probable verdicts; class is not independent daily detection."),
        ("ERA5-Land / Open-Meteo archive", "Rain and weather variables in local tables", "Historical reanalysis, not live weather."),
        ("SRTM-derived terrain", "Sampled elevation and slope values", "Cell samples, not a continuous high-resolution DEM."),
        ("HydroSHEDS HydroRIVERS v10", "Cached river network and distance features", "Static rivers; no routing simulation."),
        ("IMD / HPSDMA records", "Event-context documents", "No gridded IMD rainfall product is bundled.")]
    st.dataframe(pd.DataFrame(rows, columns=["Source", "Local evidence", "Scope / limitation"]), hide_index=True, width="stretch")
    st.markdown("#### Missing or credential-dependent sources\n- GPM IMERG needs Earthdata credentials, not configured here.\n- CDS products need an account/API key.\n- No paired RTC image set, district boundaries, or settlement/hospital/school/bridge/road inventory is bundled.")
    for name in ["DATA_PROVENANCE.md", "DATASET_READINESS_REPORT.md", "NEGATIVE_SAMPLE_AUDIT.md"]:
        path = ROOT / "reports" / name
        if path.exists():
            with st.expander(name): st.markdown(path.read_text(encoding="utf-8"))


def _retrieve(query: str, limit: int = 4):
    names = ["PROJECT_REPORT.md", "DATA_PROVENANCE.md", "PHASE_4_6_FINAL_AUDIT.md", "THIRD_EVENT_VALIDATION.md", "SATELLITE_DATA_REPORT.md", "DATASET_READINESS_REPORT.md", "FEATURE_LEAKAGE_AUDIT.md", "NEGATIVE_SAMPLE_AUDIT.md", "TRAIN_TEST_STRATEGY.md"]
    terms = {w.strip(".,:;!?()[]{}").lower() for w in query.split() if len(w) > 2}
    results = []
    for name in names:
        path = ROOT / "reports" / name
        if not path.exists(): continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        for start in range(0, len(lines), 6):
            text = "\n".join(lines[start:start+6]).strip()
            words = {w.strip(".,:;!?()[]{}").lower() for w in text.split()}
            score = len(terms & words)
            if score: results.append((score, name, start+1, min(start+6, len(lines)), text))
    return [(n,a,b,t) for _,n,a,b,t in sorted(results, reverse=True)[:limit]]


def render_research() -> None:
    st.markdown('<div class="hero"><h1>Research Center</h1><p>Methods, validation gates, limitations and source-citing search over project reports.</p><div><span class="tag">research mode</span><span class="tag">evidence first</span></div></div>', unsafe_allow_html=True)
    st.markdown("The project combines GFD/DFO event extents, Sentinel-1 RTC-derived evidence, ERA5-Land archive variables, sampled SRTM terrain and HydroRIVERS. The 2023 SAR events remain **Probable**; the 2005 DFO event is caveated. The bundled predictor uses simulated training data. No real-data model or operational forecast is available.")
    a,b,c = st.columns(3); a.metric("Real-data training gate", "NO-GO"); b.metric("2023 SAR verdicts", "2 · Probable"); c.metric("Operational warnings", "Disabled")
    st.markdown("#### Project Research Assistant · source retrieval")
    st.caption("Searches local reports and returns matching excerpts with file and line citations. This is extractive retrieval, not a generative model.")
    query = st.text_input("Ask about project data or methods", key="research_query", placeholder="For example: how are uncertain negatives treated?")
    if query:
        matches = _retrieve(query)
        if not matches: st.info("No matching passage was found in the indexed local reports.")
        for name,first,last,text in matches:
            st.markdown(f"**[reports/{name}, lines {first}–{last}]**"); st.code(text[:2200], language="markdown")
    st.markdown("#### Scientific limits\n- Non-detections are not verified dry samples by default.\n- The 2023 SAR evidence has no independent second extent product.\n- Saved benchmark metrics are synthetic.\n- Real-data issue-time and horizon labels are unresolved.\n- No hydrological routing model is included.")
    matrix = ROOT / "reports" / "FEATURE_AVAILABILITY_MATRIX.md"
    if matrix.exists():
        with st.expander("Feature availability matrix"): st.markdown(matrix.read_text(encoding="utf-8"))


@st.cache_data(show_spinner="Preparing project-evidence PDF…")
def build_pdf() -> bytes:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    data, meta = load_sar(), load_meta(); output = io.BytesIO()
    with PdfPages(output) as pdf:
        if data is not None and not data.empty:
            event_id = data.event_id.drop_duplicates().iloc[0]
            event = data.loc[data.event_id == event_id]; cells = event.drop_duplicates("location_id")
            palette = {"Rejected":"#73869b", "Uncertain":"#e5a940", "Probable":"#ed5869", "Confirmed":"#2aab8f"}
            fig,ax = plt.subplots(figsize=(11.7,8.3))
            for label,part in cells.groupby("sar_label_confidence"):
                ax.scatter(part.longitude, part.latitude, s=22, color=palette.get(label,"#8090a0"), label=f"{label} ({len(part)})", alpha=.85)
            ax.set(title=f"Historical Sentinel-1 derived evidence · {event_id}", xlabel="Longitude", ylabel="Latitude"); ax.grid(alpha=.2); ax.legend()
            fig.text(.1,.03,"Event-level classes; not a live map or date-wise detection series.",fontsize=9); pdf.savefig(fig,bbox_inches="tight"); plt.close(fig)
            fig,axes = plt.subplots(1,2,figsize=(11.7,8.3)); counts = cells.sar_label_confidence.value_counts()
            axes[0].bar(counts.index,counts.values,color=[palette.get(k,"#8090a0") for k in counts.index]); axes[0].set(title="Event-level evidence classes",ylabel="Sampled cells")
            rain = event.groupby("observation_date").cumulative_rainfall.mean(); axes[1].plot(pd.to_datetime(rain.index),rain.values,marker="o",color="#167fa0"); axes[1].set(title="Stored historical rainfall context",ylabel="Mean rainfall (mm)"); axes[1].tick_params(axis="x",labelrotation=40)
            fig.suptitle("Observed project summaries · no forecast"); pdf.savefig(fig,bbox_inches="tight"); plt.close(fig)
        fig,ax = plt.subplots(figsize=(11.7,8.3)); ax.axis("off")
        notes = ["HIMALAYAN FLASH FLOOD INTELLIGENCE PLATFORM", "", "Evidence and provenance",
            "• Sentinel-1 RTC-derived evidence and granule metadata are local project outputs.",
            "• Both 2023 SAR event verdicts remain Probable; independent extent confirmation is absent.",
            "• GFD/DFO outside-window, raw-only and no-detection rows are not all verified negatives.",
            "• The bundled predictor and saved benchmark metrics are synthetic.",
            "• ERA5-Land is historical reanalysis, not a live feed.",
            "• Terrain uses sampled values, not a continuous high-resolution DEM.", "",
            "This summary is not an operational warning, validated forecast, route-safety assessment or causal explanation.", "",
            "Sources: DATA_PROVENANCE.md; PHASE_4_6_FINAL_AUDIT.md; THIRD_EVENT_VALIDATION.md; DATASET_READINESS_REPORT.md."]
        ax.text(.07,.94,"\n".join(notes),va="top",fontsize=12); ax.set_title("Data notes and scientific limits",fontsize=15); pdf.savefig(fig,bbox_inches="tight"); plt.close(fig)
    return output.getvalue()


def render_reports() -> None:
    st.markdown('<div class="hero"><h1>Reports &amp; Downloads</h1><p>Existing datasets, evaluation artifacts and a generated evidence summary.</p><div><span class="tag">local files</span><span class="tag">provenance included</span></div></div>', unsafe_allow_html=True)
    try:
        st.download_button("Download evidence summary PDF", data=build_pdf(), file_name="himalayan_flood_evidence_summary.pdf", mime="application/pdf", key="download_evidence_pdf")
    except Exception as exc:
        st.warning(f"PDF generation unavailable: {exc}")
    items = [("Sentinel-1 event evidence", SAR, "text/csv"), ("GFD multi-event table", GFD, "text/csv"),
        ("Synthetic benchmark metrics", ROOT/"models/metrics.json", "application/json"),
        ("Phase 4.7 readiness report", ROOT/"reports/DATASET_READINESS_REPORT.md", "text/markdown"),
        ("Technical report", ROOT/"reports/FINAL_TECHNICAL_REPORT.md", "text/markdown"),
        ("Feature availability matrix", ROOT/"reports/FEATURE_AVAILABILITY_MATRIX.md", "text/markdown")]
    items = [(label,path,mime) for label,path,mime in items if path.exists()]
    st.dataframe(pd.DataFrame([{"Report or dataset":n,"File":p.name,"Bytes":p.stat().st_size} for n,p,_ in items]), hide_index=True, width="stretch")
    cols = st.columns(3)
    for i,(label,path,mime) in enumerate(items): cols[i%3].download_button(label,data=path.read_bytes(),file_name=path.name,mime=mime,key=f"download_project_{i}")


def render_platform_page(page: str, metrics: dict[str, Any] | None = None) -> None:
    if page == "2D Map": render_map()
    elif page == "Historical Event Replay": render_replay()
    elif page == "Satellite Intelligence": render_satellite()
    elif page == "Data & Provenance": render_provenance()
    elif page in ("Research", "Research Center"): render_research()
    elif page == "Reports & Downloads": render_reports()
    else: st.info(f"{page} is unavailable in this module.")

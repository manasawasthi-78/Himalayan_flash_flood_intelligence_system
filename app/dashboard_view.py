"""Dataset-driven Dashboard view.

Every data panel on this page reads the active dataset context
(:mod:`dataset_context`): the original project tables by default, or a stored
upload after the user applies it in Data & File Management. Model-artifact
panels (metrics, SHAP, source inventory) are static project outputs and are
labelled as such. The Phase 4.7 NO-GO gate is never bypassed: no model is
trained and no live probability is produced.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import dataset_context as ctx

ROOT = Path(__file__).resolve().parents[1]

GOLD = "#e0b761"
TEAL = "#3fc6d8"


def _card(key: str, value: str, sub: str = "") -> str:
    return (f'<div class="card"><div class="k">{key}</div>'
            f'<div class="v">{value}</div><div class="s">{sub}</div></div>')


def _source_strip(dash: dict, demo: dict | None, geo: dict | None) -> None:
    origin = "Project archive" if dash["origin"] == "project" else "Stored upload"
    parts = [f"<b>Tabular</b> · {dash['label']} <span class='src-tag'>{origin}</span>"]
    parts.append(f"<b>Rows</b> · {len(dash['frame']):,}")
    if demo:
        parts.append(f"<b>Terrain</b> · {demo['label']}")
    if geo:
        parts.append(f"<b>2D geometry</b> · {geo['label']}")
    st.markdown('<div class="dataset-strip">' + " &nbsp;|&nbsp; ".join(parts)
                + " &nbsp;|&nbsp; <span class='src-nogo'>NO-GO · display data only</span></div>",
                unsafe_allow_html=True)


def _cells(rows: pd.DataFrame) -> pd.DataFrame:
    grouped = rows.groupby("cell", as_index=False).agg(
        latitude=("latitude", "mean"), longitude=("longitude", "mean"),
        elevation=("elevation", "mean"), rainfall=("rainfall", "mean"),
        slope=("slope", "mean"), river_distance=("river_distance", "mean"),
        evidence=("evidence", "last"))
    return grouped


def _terrain_surface(dem: dict, key: str) -> None:
    array = np.asarray(dem["array"], dtype=float)
    lon_min, lat_min, lon_max, lat_max = dem["bounds"]
    lon = np.linspace(lon_min, lon_max, array.shape[1])
    lat = np.linspace(lat_max, lat_min, array.shape[0])
    z = np.where(np.isfinite(array), array * 2.5 / 1000.0, np.nan)
    surface = go.Figure(go.Surface(
        x=lon, y=lat, z=z, colorscale=[[0, "#123950"], [.32, "#176680"],
                                       [.62, "#258ca0"], [1, "#d7e8c2"]],
        colorbar=dict(title="Elevation<br>m", tickfont=dict(color="#b6cadc")),
        hovertemplate="Lon %{x:.3f}<br>Lat %{y:.3f}<br>Elevation %{customdata:.0f} m"
                      "<extra>Uploaded DEM</extra>",
        customdata=np.where(np.isfinite(array), array, np.nan)))
    surface.update_layout(
        height=260, margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        scene=dict(bgcolor="#091522", xaxis_title="Longitude", yaxis_title="Latitude",
                   zaxis_title="Elevation (km, 2.5x)",
                   aspectratio=dict(x=2.0, y=1.5, z=1.1),
                   camera=dict(eye=dict(x=1.4, y=1.3, z=1.0)),
                   xaxis=dict(gridcolor="#20384a", color="#8ca8bf"),
                   yaxis=dict(gridcolor="#20384a", color="#8ca8bf"),
                   zaxis=dict(gridcolor="#20384a", color="#8ca8bf")))
    st.plotly_chart(surface, width="stretch", key=f"dash_dem_{key}",
                    config={"displayModeBar": False})
    st.caption(f"Terrain surface rebuilt from **{dem['label']}** — {dem['shape'][0]}×"
               f"{dem['shape'][1]} sampled cells, {dem['min']:.0f}–{dem['max']:.0f} m, "
               f"CRS {dem['crs']}.")


def _mesh_from_cells(cells: pd.DataFrame, key: str) -> bool:
    usable = cells.dropna(subset=["latitude", "longitude", "elevation"])
    if len(usable) < 4:
        return False
    from scipy.spatial import Delaunay
    from intelligence_pages import local_xy_km
    x, y = local_xy_km(usable["longitude"], usable["latitude"])
    try:
        triangles = Delaunay(np.column_stack([x, y])).simplices
    except Exception:  # noqa: BLE001 - degenerate point set
        return False
    mesh = go.Figure(go.Mesh3d(
        x=x, y=y, z=usable["elevation"] * 2.5 / 1000,
        i=triangles[:, 0], j=triangles[:, 1], k=triangles[:, 2],
        intensity=usable["elevation"], showscale=True, opacity=.93,
        colorscale=[[0, "#123950"], [.32, "#176680"], [.62, "#258ca0"], [1, "#d7e8c2"]],
        colorbar=dict(title="Elevation<br>m", tickfont=dict(color="#b6cadc")),
        customdata=usable[["latitude", "longitude", "elevation"]].to_numpy(),
        hovertemplate="Lat %{customdata[0]:.3f}<br>Lon %{customdata[1]:.3f}"
                      "<br>Elevation %{customdata[2]:.0f} m<extra></extra>",
        name="Elevation surface"))
    mesh.update_layout(
        height=260, margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        scene=dict(bgcolor="#091522", xaxis_title="Easting (km, local)",
                   yaxis_title="Northing (km, local)",
                   zaxis_title="Elevation (m, 2.5x)",
                   aspectratio=dict(x=2.2, y=1.5, z=1.3),
                   camera=dict(eye=dict(x=1.55, y=1.35, z=1.05)),
                   xaxis=dict(gridcolor="#20384a", color="#8ca8bf"),
                   yaxis=dict(gridcolor="#20384a", color="#8ca8bf"),
                   zaxis=dict(gridcolor="#20384a", color="#8ca8bf")))
    st.plotly_chart(mesh, width="stretch", key=f"dash_mesh_{key}",
                    config={"displayModeBar": False})
    return True


def render_dashboard(metrics: dict, best: str, test_best: dict, thr: float) -> None:
    dash = ctx.dashboard_source()
    if dash is None:
        st.error("No tabular dataset is available. Upload a CSV in Data & File "
                 "Management or restore the original project dataset.")
        return
    frame: pd.DataFrame = dash["frame"]
    is_project = dash["origin"] == "project"
    demo = ctx.active_dem()
    geo = ctx.active_geometry()
    stamp = str(ctx.version())
    _source_strip(dash, demo, geo)

    # ---------------- controls ----------------
    if is_project:
        events = frame[["event_id", "event_name"]].drop_duplicates().reset_index(drop=True)
        event_ids = events["event_id"].tolist()
        if st.session_state.get("dash_event") not in event_ids:
            st.session_state["dash_event"] = event_ids[0]
        event_id = st.selectbox(
            "Historical event", event_ids,
            format_func=lambda value: events.loc[events["event_id"] == value,
                                                 "event_name"].iloc[0],
            key="dash_event")
        event_rows = frame.loc[frame["event_id"] == event_id].copy()
        dates = sorted(event_rows["date"].dropna().astype(str).unique().tolist())
        if not dates:
            st.error("The selected event has no dated observations.")
            return
        if st.session_state.get("sar_selected_date") not in dates:
            st.session_state["sar_selected_date"] = dates[0]
        controls = st.columns([1.2, 1.6, 1.2])
        controls[0].caption(f"Event · {len(event_rows):,} rows")
        date = controls[1].select_slider("Observation date", options=dates,
                                         key="sar_selected_date")
        controls[2].caption(f"Selected · {date}")
        rows = event_rows.loc[event_rows["date"].astype(str) == date].copy()
    else:
        rows = frame.copy()
        dates = sorted(rows["date"].dropna().astype(str).unique().tolist())
        st.caption(f"Active upload · **{dash['label']}** · {len(rows):,} rows · "
                   f"value column `{dash['mapping'].get('value')}` · every date in the "
                   "file is included. Switch or reset in Data & File Management → "
                   "Dashboard data.")
        date = dates[-1] if dates else "all rows"

    if rows.empty:
        st.warning("The active selection has no rows. Choose another date or dataset.")
        return
    cells = _cells(rows)
    usable_cells = cells.dropna(subset=["latitude", "longitude"])

    # ---------------- terrain / map ----------------
    map_col, risk_col = st.columns([2.25, .84], gap="small")
    with map_col:
        with st.container(border=True):
            title_col, compass_col = st.columns([8, .35])
            with title_col:
                terrain_label = demo["label"] if demo else "cell elevations"
                st.markdown('<div class="map-headline"><div class="dash-title">'
                            'Active dataset · terrain</div>'
                            f'<span>surface · {terrain_label}</span></div>',
                            unsafe_allow_html=True)
            with compass_col:
                st.markdown('<div class="compass">N ↑</div>', unsafe_allow_html=True)
            view = st.radio("View", ["3D terrain", "2D map"], horizontal=True,
                            key="terrain_view", label_visibility="collapsed")
            if view == "3D terrain":
                if demo is not None:
                    _terrain_surface(demo, stamp)
                elif usable_cells.empty:
                    st.info("3D terrain needs latitude/longitude columns in the active "
                            "table, or an uploaded GeoTIFF in the terrain slot.")
                elif not _mesh_from_cells(cells, stamp):
                    st.info("The active table has too few distinct cells with elevation "
                            "to build a terrain surface. Apply an elevation GeoTIFF in "
                            "Data & File Management → Dashboard data.")
                else:
                    st.caption(f"Surface triangulated from **{dash['label']}** cell "
                               f"elevations ({len(usable_cells)} cells, column "
                               f"`{dash['mapping'].get('elevation')}`). No DEM applied.")
            else:
                if usable_cells.empty:
                    st.info("A 2D map needs latitude/longitude columns in the active "
                            "table, or an uploaded GeoJSON in the geometry slot.")
                else:
                    fig = px.scatter_geo(
                        usable_cells, lat="latitude", lon="longitude",
                        color="elevation" if usable_cells["elevation"].notna().any() else None,
                        hover_name="cell",
                        hover_data={"elevation": ":,.0f", "rainfall": ":.1f"},
                        color_continuous_scale=["#123950", "#176680", "#258ca0", "#d7e8c2"],
                        projection="mercator")
                    if geo:
                        for trace in ctx.geometry_traces(
                                geo["payload"], name=f"Uploaded geometry · {geo['label']}"):
                            fig.add_trace(trace)
                        lon_min, lat_min, lon_max, lat_max = geo["bounds"]
                        pad_lon = max(.15, (lon_max - lon_min) * .25)
                        pad_lat = max(.15, (lat_max - lat_min) * .25)
                        fig.update_geos(lataxis_range=[lat_min - pad_lat, lat_max + pad_lat],
                                        lonaxis_range=[lon_min - pad_lon, lon_max + pad_lon])
                    fig.update_geos(showland=True, landcolor="#091522", showocean=True,
                                    oceancolor="#08131e", showcountries=True,
                                    countrycolor="#456176")
                    fig.update_layout(height=300, margin=dict(l=0, r=0, t=4, b=0),
                                      paper_bgcolor="rgba(0,0,0,0)",
                                      geo=dict(bgcolor="#091522"),
                                      font=dict(color="#c4d6e5"),
                                      uirevision=stamp)
                    st.plotly_chart(fig, width="stretch",
                                    key=f"dash_geo_{stamp}",
                                    config={"displayModeBar": False})
                    st.caption(f"Points: **{dash['label']}** rows with coordinates"
                               + (f"; outline: **{geo['label']}**." if geo else "."))
            if usable_cells.empty and geo:
                overlay = go.Figure()
                for trace in ctx.geometry_traces(
                        geo["payload"], name=f"Uploaded geometry · {geo['label']}"):
                    overlay.add_trace(trace)
                overlay.update_layout(height=300, margin=dict(l=0, r=0, t=4, b=0),
                                      paper_bgcolor="rgba(0,0,0,0)",
                                      geo=dict(bgcolor="#091522", showland=True,
                                               landcolor="#091522",
                                               showcountries=True),
                                      font=dict(color="#c4d6e5"))
                st.plotly_chart(overlay, width="stretch", key=f"dash_geo_only_{stamp}",
                                config={"displayModeBar": False})
                st.caption(f"Uploaded geometry from **{geo['label']}** "
                           f"({geo['features']} feature(s)).")

    with risk_col:
        with st.container(border=True):
            st.markdown('<div class="dash-title">Flood Risk Index</div>'
                        '<div class="dash-subtitle">No validated live score</div>',
                        unsafe_allow_html=True)
            risk_gauge = go.Figure(go.Pie(
                labels=["Very High", "High", "Moderate", "Low", "Very Low", ""],
                values=[1, 1, 1, 1, 1, 5], hole=.68, rotation=180, sort=False,
                direction="clockwise",
                marker=dict(colors=["#ed5367", "#fa8d48", "#f4c252", "#46ce9a",
                                    "#258cb0", "rgba(0,0,0,0)"],
                            line=dict(color="#0b192b", width=2)),
                textinfo="none", hoverinfo="skip"))
            risk_gauge.update_layout(height=116, margin=dict(l=0, r=0, t=0, b=0),
                                     showlegend=False, paper_bgcolor="rgba(0,0,0,0)")
            risk_gauge.add_annotation(x=.5, y=.28,
                                      text="<b>N/A</b><br><span style='font-size:9px'>"
                                           "LIVE SCORE</span>",
                                      showarrow=False, font=dict(size=17, color="#eaf4fb"))
            st.plotly_chart(risk_gauge, width="stretch",
                            config={"displayModeBar": False}, key=f"dash_gauge_{stamp}")
            st.markdown('<div class="dash-meta"><span>Category</span><b>Unavailable</b>'
                        '</div><div class="dash-meta"><span>Confidence</span>'
                        '<b>Not validated</b></div>', unsafe_allow_html=True)
            st.markdown('<div class="dash-alert"><b>Alert inactive</b><br>No validated '
                        'live rainfall feed or real-trained operational model is '
                        'connected. Uploaded data is display evidence only.</div>',
                        unsafe_allow_html=True)

    # ---------------- statistics from the active data ----------------
    st.markdown("")
    stats = st.columns(4)
    stats[0].markdown(_card("Rows (active)", str(len(rows)), dash["label"]),
                      unsafe_allow_html=True)
    stats[1].markdown(_card("Mean rainfall",
                            f"{rows['rainfall'].mean():.1f} mm",
                            f"column `{dash['mapping'].get('value')}`"),
                      unsafe_allow_html=True)
    stats[2].markdown(_card("Peak rainfall", f"{rows['rainfall'].max():.1f} mm",
                            f"{len(cells):,} distinct cells"),
                      unsafe_allow_html=True)
    elevation = rows["elevation"].dropna()
    stats[3].markdown(_card("Median elevation",
                            f"{elevation.median():.0f} m" if not elevation.empty else "n/a",
                            "from the active table"), unsafe_allow_html=True)

    scope = ("rows in the selected event date" if is_project
             else "all rows in the uploaded table")
    if st.session_state.get("dash_event") and is_project:
        scope = f"event {event_id}{'' if date is None else f' · {date}'}"
    st.caption(f"Statistics computed live from **{dash['label']}** ({scope}); "
               f"{len(rows):,} rows, {len(cells):,} cells. No cached values.")

    # ---------------- trends / distribution / insights ----------------
    mid1, mid2, mid3 = st.columns([1.2, .88, 1.0], gap="small")
    with mid1:
        with st.container(border=True):
            st.markdown('<div class="dash-title">Rainfall Trend</div>'
                        f'<div class="dash-subtitle">{dash["label"]}</div>',
                        unsafe_allow_html=True)
            trend = (rows.dropna(subset=["date"]).groupby("date", as_index=False)
                     .agg(rainfall=("rainfall", "mean")))
            try:
                trend["date"] = pd.to_datetime(trend["date"])
                x_values = trend["date"]
                x_title = "Date"
            except (ValueError, TypeError):
                x_values = trend["date"].astype(str)
                x_title = "Period"
            trend_fig = go.Figure(go.Scatter(
                x=x_values, y=trend["rainfall"], mode="lines+markers",
                name="Mean rainfall", line=dict(color="#33b9ed", width=2),
                marker=dict(size=4, color="#73def1")))
            trend_fig.update_layout(
                height=140, margin=dict(l=4, r=3, t=2, b=0),
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                xaxis=dict(title=x_title, gridcolor="#1c354b", tickfont=dict(size=8)),
                yaxis=dict(title="mm", gridcolor="#1c354b", tickfont=dict(size=8)),
                uirevision=stamp)
            st.plotly_chart(trend_fig, width="stretch",
                            key=f"dash_trend_{stamp}",
                            config={"displayModeBar": False})
            st.caption(f"Source: {dash['label']} · mean of "
                       f"`{dash['mapping'].get('value')}` by "
                       f"`{dash['mapping'].get('date')}`.")
            with st.expander("Data used by these visualizations"):
                peak = float(trend["rainfall"].max()) if not trend.empty else float("nan")
                st.markdown(f"Source: **{dash['label']}** · value column "
                            f"`{dash['mapping'].get('value')}` · date column "
                            f"`{dash['mapping'].get('date')}` · {len(trend)} trend "
                            f"points · peak mean {peak:.2f} mm · mean rainfall "
                            f"{rows['rainfall'].mean():.2f} mm · {len(rows):,} rows")
                st.table(trend.assign(date=trend["date"].astype(str)).rename(
                    columns={"date": "period", "rainfall": "mean rainfall (mm)"}))
    with mid2:
        with st.container(border=True):
            st.markdown('<div class="dash-title">Distribution</div>'
                        '<div class="dash-subtitle">Active dataset</div>',
                        unsafe_allow_html=True)
            evidence = rows["evidence"].dropna() if rows["evidence"].notna().any() else None
            if evidence is not None and not evidence.empty:
                counts = evidence.value_counts()
                donut = go.Figure(go.Pie(
                    labels=counts.index.tolist(), values=counts.values.tolist(),
                    hole=.7, sort=False, textinfo="none",
                    marker=dict(line=dict(color="#0b192b", width=2)),
                    hovertemplate="%{label}: %{value} rows<extra></extra>"))
                donut.update_layout(height=130, margin=dict(l=0, r=0, t=0, b=0),
                                    showlegend=True, paper_bgcolor="rgba(0,0,0,0)",
                                    legend=dict(font=dict(size=8, color="#c5d9e8"),
                                                orientation="h", y=-.12),
                                    uirevision=stamp)
                st.plotly_chart(donut, width="stretch",
                                key=f"dash_dist_{stamp}",
                                config={"displayModeBar": False})
                st.caption(f"Evidence column `{dash['mapping'].get('evidence')}` · "
                           f"{dash['label']}.")
            else:
                hist = go.Figure(go.Histogram(x=rows["rainfall"], nbinsx=18,
                                              marker_color="#2f9fc4"))
                hist.update_layout(height=130, margin=dict(l=0, r=0, t=0, b=0),
                                   paper_bgcolor="rgba(0,0,0,0)",
                                   plot_bgcolor="rgba(0,0,0,0)",
                                   xaxis=dict(title="mm", tickfont=dict(size=8)),
                                   yaxis=dict(tickfont=dict(size=8)),
                                   uirevision=stamp)
                st.plotly_chart(hist, width="stretch", key=f"dash_dist_{stamp}",
                                config={"displayModeBar": False})
                st.caption("No evidence column in this table — showing the rainfall "
                           "distribution instead. No label is inferred.")
    with mid3:
        with st.container(border=True):
            st.markdown('<div class="dash-title">Key Insights</div>'
                        f'<div class="dash-subtitle">{dash["label"]}</div>',
                        unsafe_allow_html=True)
            lines = [
                f"{len(rows):,} rows across {len(cells):,} cells",
                f"Mean rainfall {rows['rainfall'].mean():.1f} mm · "
                f"max {rows['rainfall'].max():.1f} mm",
            ]
            if not elevation.empty:
                lines.append(f"Median elevation {elevation.median():.0f} m")
            if evidence is not None and not evidence.empty:
                top = evidence.value_counts()
                lines.append(f"Most common evidence: {top.index[0]} "
                             f"({top.iloc[0]:,} rows)")
            if is_project:
                lines.append(f"Event · {event_id}")
            for line in lines:
                st.markdown(f'<div class="dash-insight"><span class="dash-bullet">●</span>'
                            f'{line}</div>', unsafe_allow_html=True)
            st.caption("All values recomputed from the active dataset on every run.")
            st.button("Change dataset", key="dashboard_change_dataset", width="stretch",
                      on_click=_go_file_manager)

    # ---------------- static model artifacts ----------------
    bot1, bot2, bot3 = st.columns([.95, 1.08, 1.0], gap="small")
    with bot1:
        with st.container(border=True):
            st.markdown('<div class="dash-title">Model Performance</div>'
                        '<div class="dash-subtitle">Synthetic benchmark · held-out test '
                        'metrics</div>', unsafe_allow_html=True)
            for col, (label, value) in zip(st.columns(3), [
                    ("F1-score", test_best["f1"]), ("ROC-AUC", test_best["roc_auc"]),
                    ("PR-AUC", test_best["pr_auc"])]):
                col.markdown(f'<div class="metric-ring" style="--progress:'
                             f'{float(value)*100:.1f}%"><span>{float(value):.2f}</span>'
                             f'</div><div class="metric-label">{label}</div>',
                             unsafe_allow_html=True)
            st.caption("Model artifacts are unchanged by dataset switching.")
            st.button("View details", key="dashboard_model_details", width="stretch",
                      on_click=_navigate, args=("Model Insights",))
    with bot2:
        with st.container(border=True):
            st.markdown('<div class="dash-title">Explainable AI</div>'
                        '<div class="dash-subtitle">SHAP summary · simulation-trained '
                        'model</div>', unsafe_allow_html=True)
            shap_path = ROOT / "reports" / "figures" / "18_shap_summary.png"
            if shap_path.exists():
                st.image(str(shap_path), width=200)
            else:
                st.caption("SHAP summary figure unavailable.")
            st.button("View SHAP", key="dashboard_shap", width="stretch",
                      on_click=_navigate, args=("Explainability",))
    with bot3:
        with st.container(border=True):
            st.markdown('<div class="dash-title">Data Sources</div>'
                        '<div class="dash-subtitle">Verified local project sources</div>',
                        unsafe_allow_html=True)
            multi_meta = json.loads((ROOT / "data" / "processed" /
                                     "multi_event_summary.json").read_text(encoding="utf-8"))
            sar_meta = json.loads((ROOT / "data" / "processed" /
                                   "third_event_meta.json").read_text(encoding="utf-8"))
            gfd_events = len(multi_meta["events"])
            sar_events = len(sar_meta["events"])
            coverage = sum(float(event.get("grid_coverage_event_pct", 0))
                           for event in sar_meta["events"]) / max(1, sar_events)
            st.markdown(f'<span class="source-pill">GFD/DFO · {gfd_events} events</span>'
                        f'<span class="source-pill">Sentinel-1 · {sar_events} probable '
                        f'events</span>', unsafe_allow_html=True)
            st.markdown(f'<div class="dash-meta"><span>'
                        f'{multi_meta["events"][0]["cells"]} GFD cells/event</span>'
                        f'<b>{coverage:.1f}% SAR coverage</b></div>',
                        unsafe_allow_html=True)
            st.button("View provenance", key="dashboard_provenance", width="stretch",
                      on_click=_navigate, args=("Data & Provenance",))
            st.caption("Historical snapshots; no live feeds.")


def _navigate(target: str) -> None:
    mapping = {"Model Insights": ("Explainability", "Model Insights"),
               "Explainability": ("Explainability", "Model Insights"),
               "Data & Provenance": ("Data & Provenance", "Data Sources")}
    top, sidebar = mapping[target]
    st.session_state["active_page"] = target
    st.session_state["main_navigation"] = top
    st.session_state["sidebar_navigation"] = sidebar
    st.session_state["module_navigation"] = "Select a module"


def _go_file_manager() -> None:
    st.session_state["active_page"] = "Data & File Management"
    st.session_state["main_navigation"] = "Data & File Management"
    st.session_state["sidebar_navigation"] = "File Management"
    st.session_state["module_navigation"] = "Select a module"
    st.session_state["fm_active_tab"] = "Dashboard data"

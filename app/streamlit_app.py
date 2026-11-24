"""Flash-Flood Risk Prediction -- Streamlit dashboard.

Run with:
    streamlit run app/streamlit_app.py

Tabs
----
1. Risk Prediction   : live what-if scoring for one location/time window.
2. Location Map      : the same scenario scored across all hilly stations.
3. Model Performance : comparison, ROC/PR, confusion matrix, lead time.
4. Explainability    : global importances (native / permutation / SHAP) + local.
5. About & Data      : provenance, schema, how to reproduce.

Design rule enforced here: the **binary model output** (0/1 at the tuned
threshold) is always displayed separately from the **risk-level band**
(Low/Moderate/High), which is a presentation layer defined in
``floodrisk.predict.RISK_BANDS``.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from floodrisk.config import (  # noqa: E402
    CLEAN_DATASET_PATH,
    FIGURES_DIR,
    LOCATIONS_PATH,
    METRICS_PATH,
    TARGET,
)
from floodrisk.predict import RISK_MESSAGES, FloodRiskPredictor, risk_level  # noqa: E402

st.set_page_config(page_title="Flash-Flood Risk | Hilly Terrain",
                   page_icon="\u26a0", layout="wide",
                   initial_sidebar_state="expanded")
pio.templates.default = "plotly_dark"

# --------------------------------------------------------------------------- #
# Styling
# --------------------------------------------------------------------------- #
st.markdown("""
<style>
:root{color-scheme:dark}html,body,[data-testid="stAppViewContainer"]{background:#07111f;color:#e7eef8} [data-testid="stHeader"]{background:rgba(7,17,31,.88)} .block-container{padding-top:1.2rem;padding-bottom:2rem;max-width:1600px} #MainMenu,footer{visibility:hidden}
[data-testid="stSidebar"]{background:linear-gradient(180deg,#09182a,#07111f);border-right:1px solid #18334e} [data-testid="stSidebar"] *{color:#d9e7f5}
.hero{background:radial-gradient(ellipse at 78% 0%,rgba(20,174,221,.22),transparent 42%),linear-gradient(115deg,#0c1e34,#0a2942 70%,#092b3c);color:#fff;padding:24px 28px;border:1px solid #1a4662;border-radius:16px;box-shadow:0 12px 36px rgba(0,0,0,.25),inset 0 1px rgba(121,221,255,.08);margin-bottom:16px}.hero h1{font-size:1.8rem;margin:0 0 6px;color:#f4f9ff;letter-spacing:.15px}.hero p{margin:0;color:#adc4d9;font-size:.95rem}.hero .tag{display:inline-block;background:rgba(19,180,223,.09);border:1px solid rgba(73,205,237,.25);color:#73def1;padding:4px 10px;border-radius:999px;font-size:.68rem;letter-spacing:.55px;text-transform:uppercase;margin:12px 6px 0 0}
.card{background:linear-gradient(145deg,#102139,#0b192b);border:1px solid #1b3c58;border-radius:13px;padding:15px 17px;box-shadow:0 8px 24px rgba(0,0,0,.16);height:100%}.card .k{font-size:.69rem;text-transform:uppercase;letter-spacing:.9px;color:#8da9c1}.card .v{font-size:1.52rem;font-weight:700;color:#f0f7ff;line-height:1.22}.card .s{font-size:.76rem;color:#91a8be}.pill{display:inline-block;padding:5px 13px;border-radius:999px;font-weight:700;font-size:.78rem;letter-spacing:.5px}.pill-high{background:#401e2a;color:#ff8290;border:1px solid #853949}.pill-mod{background:#3d311b;color:#ffd274;border:1px solid #795f2c}.pill-low{background:#12372f;color:#67dfb1;border:1px solid #28664e}.binary{background:#102a43;color:#dff7ff;border:1px solid #1d6384;border-radius:9px;padding:9px 13px;font-size:.9rem;font-weight:600;display:inline-block}.note{font-size:.79rem;color:#a7bdcf;border-left:3px solid #27c0dc;padding:7px 12px;background:#0d2032;border-radius:0 8px 8px 0}
[data-testid="stMetric"]{background:#0d1c2e;border:1px solid #1b3a54;padding:12px;border-radius:12px}[data-testid="stMetricLabel"]{color:#8da9c1}[data-testid="stMetricValue"]{color:#f1f7ff}
[data-testid="stTabs"] button{color:#9fb6ca}[data-testid="stTabs"] button[aria-selected="true"]{color:#59d9ef;border-bottom-color:#32c8e4} .stButton>button,.stDownloadButton>button{background:#102a43;color:#dcf8ff;border:1px solid #236181;border-radius:9px}.stButton>button:hover,.stDownloadButton>button:hover{border-color:#56d6ec;color:white}
[data-testid="stExpander"]{border:1px solid #1b3c58;border-radius:11px;background:#0b1929} [data-testid="stDataFrame"]{border:1px solid #1b3c58;border-radius:10px;overflow:hidden}
.app-header{display:flex;align-items:center;justify-content:space-between;gap:18px;margin:0 0 12px;padding:14px 18px;background:linear-gradient(100deg,#0b2035,#0a2a42);border:1px solid #1b4963;border-radius:14px}.app-header h1{font-size:1.16rem;color:#f3f8ff;margin:0}.app-header p{font-size:.78rem;color:#9fb8cc;margin:4px 0 0}.app-state{font-size:.7rem;letter-spacing:.7px;text-transform:uppercase;color:#69dbea;background:#103346;border:1px solid #1b6573;padding:7px 10px;border-radius:99px;white-space:nowrap}.block-container{max-width:none;padding:.65rem 1rem 1rem!important}
[data-testid="stSidebar"]{width:238px!important;min-width:238px!important;background:linear-gradient(180deg,#081626,#07111f)!important;border-right:1px solid #183b57!important}[data-testid="stSidebar"]>div{width:238px!important}
[data-testid="stVerticalBlockBorderWrapper"]{background:linear-gradient(145deg,rgba(15,34,55,.97),rgba(9,23,39,.98))!important;border:1px solid #1b3d59!important;border-radius:12px!important;padding:9px 11px!important;box-shadow:0 7px 24px rgba(0,0,0,.18)}[data-testid="stVerticalBlockBorderWrapper"]>div{gap:.35rem!important}
.dash-title{font-size:.83rem;font-weight:700;color:#eff7ff;margin:0}.dash-subtitle{font-size:.65rem;color:#91abc0;margin:2px 0 6px}.dash-kicker{font-size:.62rem;font-weight:700;letter-spacing:1.1px;text-transform:uppercase;color:#53d7ec}
.dash-chip{display:inline-block;color:#90cddd;background:#0b2a3b;border:1px solid #1d5369;border-radius:999px;padding:3px 8px;font-size:.62rem}.dash-alert{background:linear-gradient(110deg,#351b28,#251724);border:1px solid #753441;border-left:3px solid #f35f71;border-radius:9px;padding:8px 10px;color:#ffdce0;font-size:.72rem}.dash-alert b{color:#ff7180}.dash-meta{display:flex;justify-content:space-between;color:#8fa9bf;font-size:.65rem}.dash-insight{padding:5px 0;border-bottom:1px solid rgba(65,108,139,.25);font-size:.69rem;color:#d3e1ee}.dash-bullet{color:#52d8b2;margin-right:5px}
.metric-ring{width:54px;height:54px;border-radius:50%;background:conic-gradient(#37d5e9 var(--progress),#20354a 0);display:grid;place-items:center;position:relative;margin:2px auto 4px}.metric-ring:before{content:"";position:absolute;width:43px;height:43px;border-radius:50%;background:#0b1929}.metric-ring span{z-index:1;color:#f2f8ff;font-weight:700;font-size:.7rem}.metric-label{text-align:center;color:#a9bfd2;font-size:.61rem;text-transform:uppercase;letter-spacing:.5px}.source-pill{display:inline-block;border:1px solid #21445e;border-radius:6px;padding:4px 6px;margin:2px;color:#aac1d3;font-size:.61rem}.mountain-art{margin-top:12px;padding:12px 8px 2px;text-align:center;border-top:1px solid #18364e}.mountain-art svg{width:100%;height:74px}.mountain-art b{display:block;color:#69d8e9;font-size:.73rem;letter-spacing:.4px}.compass{border:1px solid #27516e;border-radius:50%;width:30px;height:30px;text-align:center;line-height:28px;color:#9cecff;font-size:.7rem}.app-header{min-height:54px;margin-bottom:8px;padding:8px 16px}.app-header h1{font-size:1.05rem}.app-header p{font-size:.72rem}.app-update{font-size:.65rem;color:#93a9ba;white-space:nowrap}.profile-icon{display:inline-grid;place-items:center;width:27px;height:27px;border-radius:50%;background:#12344b;border:1px solid #25627a;color:#a7eff5;font-size:.9rem}.app-state{font-size:.62rem;padding:5px 8px}header[data-testid="stHeader"],[data-testid="stAppDeployButton"],[data-testid="stToolbar"]{display:none!important;height:0!important;min-height:0!important;visibility:hidden!important}
[data-testid="stVerticalBlock"]{gap:.22rem!important}.block-container{padding:.08rem .7rem .25rem!important}
[data-testid="stVerticalBlockBorderWrapper"]{padding:5px 7px!important}
.stApp [data-testid="stRadio"] label{color:#a9c1d5!important;font-size:.68rem!important}
.stApp [data-testid="stRadio"] label:has(input:checked){background:#0d3852!important;border:1px solid #28728f!important;border-radius:8px!important;color:#ecfaff!important}
.stApp [data-testid="stRadio"] input[type="radio"]{accent-color:#29c1df}
[data-testid="stSidebar"] [data-testid="stRadio"] label{padding:6px 8px!important;border-radius:7px!important}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked){background:#10354b!important;border:1px solid #205c77!important}[data-testid="stRadio"] div[role="radio"]{color:#a9c1d5!important;padding:4px 8px!important;border-radius:8px!important}[data-testid="stRadio"] div[role="radio"][aria-checked="true"]{color:#65dff0!important;background:#0d3852!important;border:1px solid #28728f!important}[data-testid="stRadio"] div[role="radio"] svg{display:none!important}
[data-testid="stAlert"]{background:#2a2618!important;border:1px solid #66592d!important;color:#f7dfa1!important}
[data-testid="stAlert"] p{color:#f7dfa1!important}.stSelectbox label,.stSelectSlider label,.stRadio label{color:#91abc0!important}.map-headline{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;margin-bottom:8px}.map-headline span{font-size:.63rem;color:#91abc0}.sidebar-data-note{background:linear-gradient(100deg,#102b3d,#0b2638);border:1px solid #215267;border-left:3px solid #2ac7dc;border-radius:8px;padding:8px;margin-bottom:7px;color:#c4e5ef;font-size:.68rem;line-height:1.45}.sidebar-data-note b{color:#62dcea}.stApp div[data-testid="stVerticalBlockBorderWrapper"],.stApp div[data-testid="stVerticalBlockBorderWrapper"]>div{border:1px solid #214866!important;border-radius:12px!important}</style>
""", unsafe_allow_html=True)


# --------------------------------------------------------------------------- #
# Cached resources
# --------------------------------------------------------------------------- #
@st.cache_resource(show_spinner="Loading trained modelâ€¦")
def load_predictor():
    return FloodRiskPredictor.load()


@st.cache_data(show_spinner=False)
def load_metrics() -> dict | None:
    if not METRICS_PATH.exists():
        return None
    return json.loads(METRICS_PATH.read_text())


@st.cache_data(show_spinner=False)
def load_dataset() -> pd.DataFrame | None:
    if not CLEAN_DATASET_PATH.exists():
        return None
    return pd.read_csv(CLEAN_DATASET_PATH)


@st.cache_data(show_spinner=False)
def load_stations() -> pd.DataFrame:
    if LOCATIONS_PATH.exists():
        return pd.read_csv(LOCATIONS_PATH)
    df = load_dataset()
    return (df.groupby(["location_name", "state"])
              .agg(latitude=("latitude", "mean"), longitude=("longitude", "mean"),
                   elevation_m=("elevation_m", "mean"), slope_deg=("slope_deg", "mean"),
                   river_proximity_m=("river_proximity_m", "mean"),
                   drainage_density_km_per_km2=("drainage_density_km_per_km2", "mean"))
              .reset_index())


# --------------------------------------------------------------------------- #
@st.cache_data(show_spinner="Loading verified terrain cells…")
def load_sar_cells() -> pd.DataFrame | None:
    path = ROOT / "data" / "processed" / "third_event_dataset.csv"
    if not path.exists():
        return None
    return pd.read_csv(path)
# Small UI helpers
# --------------------------------------------------------------------------- #
def hero(title: str, subtitle: str, tags: list[str]) -> None:
    tag_html = "".join(f'<span class="tag">{t}</span>&ensp;' for t in tags)
    st.markdown(f'<div class="hero"><h1>{title}</h1><p>{subtitle}</p>'
                f'<div>{tag_html}</div></div>', unsafe_allow_html=True)


def card(key: str, value: str, sub: str = "") -> str:
    return (f'<div class="card"><div class="k">{key}</div>'
            f'<div class="v">{value}</div><div class="s">{sub}</div></div>')


def risk_pill(level: str) -> str:
    cls = {"High": "pill-high", "Moderate": "pill-mod", "Low": "pill-low"}[level]
    return f'<span class="pill {cls}">{level.upper()} RISK</span>'


def gauge(prob: float, threshold: float) -> go.Figure:
    color = "#b03a2e" if prob >= 0.65 else ("#d68910" if prob >= 0.35 else "#1e8449")
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=prob * 100,
        number={"suffix": "%", "font": {"size": 34, "color": "#eef7ff"}},
        gauge={
            "axis": {"range": [0, 100], "tickwidth": 1, "tickcolor": "#8fa3b5"},
            "bar": {"color": color, "thickness": 0.32},
            "bgcolor": "#0c1929",
            "borderwidth": 0,
            "steps": [
                {"range": [0, 35], "color": "#eafaf1"},
                {"range": [35, 65], "color": "#fef5e7"},
                {"range": [65, 100], "color": "#fdecea"},
            ],
            "threshold": {"line": {"color": "#0b2545", "width": 3},
                          "thickness": 0.85, "value": threshold * 100},
        },
    ))
    fig.update_layout(height=250, margin=dict(l=18, r=18, t=22, b=8),
                      paper_bgcolor="rgba(0,0,0,0)")
    return fig


NUM_INPUTS = [
    ("rainfall_intensity_mm_hr", "Rainfall intensity (mm/hr)", 0.0, 80.0, 0.5, 8.0),
    ("cumulative_rainfall_mm", "Cumulative rainfall (mm)", 0.0, 400.0, 1.0, 60.0),
    ("prev_rainfall_history_mm", "Rain, previous 7 days (mm)", 0.0, 500.0, 1.0, 90.0),
    ("soil_moisture_pct", "Soil moisture (%)", 2.0, 60.0, 0.5, 32.0),
    ("slope_deg", "Terrain slope (Â°)", 0.0, 55.0, 0.5, 24.0),
    ("elevation_m", "Elevation (m)", 100.0, 4000.0, 10.0, 1500.0),
    ("river_proximity_m", "River proximity (m)", 20.0, 6000.0, 10.0, 800.0),
    ("drainage_density_km_per_km2", "Drainage density (km/kmÂ²)", 0.3, 8.0, 0.1, 3.0),
    ("temperature_c", "Temperature (Â°C)", -10.0, 45.0, 0.5, 20.0),
    ("humidity_pct", "Humidity (%)", 15.0, 100.0, 1.0, 78.0),
]
WINDOWS = [1, 3, 6, 12, 24]
LAND_COVERS = ["Forest", "Shrubland", "Grassland", "Agriculture", "Barren", "Urban"]


def input_widget(col: str, label: str, lo: float, hi: float, step: float, default: float):
    key = f"in_{col}"
    if key not in st.session_state:
        st.session_state[key] = float(min(max(default, lo), hi))
    return st.number_input(label, min_value=float(lo), max_value=float(hi),
                           step=float(step), key=key)


def apply_station_defaults(station_name: str) -> None:
    """Copy a station's static terrain into the input widgets."""
    stations = load_stations()
    row = stations.loc[stations["location_name"] == station_name]
    if row.empty:
        return
    row = row.iloc[0]
    st.session_state["in_slope_deg"] = float(min(max(row["slope_deg"], 0.0), 55.0))
    st.session_state["in_elevation_m"] = float(min(max(row["elevation_m"], 100.0), 4000.0))
    st.session_state["in_river_proximity_m"] = float(min(max(row["river_proximity_m"], 20.0), 6000.0))
    st.session_state["in_drainage_density_km_per_km2"] = float(
        min(max(row["drainage_density_km_per_km2"], 0.3), 8.0))
    st.session_state["lat"] = float(row["latitude"])
    st.session_state["lon"] = float(row["longitude"])


# --------------------------------------------------------------------------- #
# Guard: model present?
# --------------------------------------------------------------------------- #
if not METRICS_PATH.exists():
    hero("Flash-Flood Risk Prediction", "Hilly-terrain flash-flood classifier", ["SIH 2026"])
    st.error("No trained model found. Run these two commands first:")
    st.code("python scripts/build_dataset.py --rows-per-location 1200\n"
            "python scripts/run_training.py", language="bash")
    st.stop()

predictor = load_predictor()
metrics = load_metrics()
stations = load_stations()
dataset = load_dataset()
best = metrics["best_model"]
test_best = metrics["test"][best]
thr = predictor.threshold
TOP_NAV = ["Dashboard", "Prediction", "3D Explorer", "Explainability", "Data & Provenance", "Research"]
SIDEBAR_TO_PAGE = {"Overview":"Dashboard","Risk Prediction":"Prediction","3D Map":"3D Explorer","Model Insights":"Model Insights","Data Sources":"Data & Provenance","Reports":"Reports & Downloads","Settings":"Settings"}
MODULE_TO_PAGE = {"Select a module":"Dashboard","2D Map":"2D Map","Historical Event Replay":"Historical Event Replay","Satellite Intelligence":"Satellite Intelligence","Explainable AI":"Explainability","Research Center":"Research Center","Reports & Downloads":"Reports & Downloads"}
PAGE_TO_SIDEBAR = {"Dashboard":"Overview","Prediction":"Risk Prediction","3D Explorer":"3D Map","2D Map":"3D Map","Historical Event Replay":"3D Map","Satellite Intelligence":"Data Sources","Explainability":"Model Insights","Model Insights":"Model Insights","Data & Provenance":"Data Sources","Research":"Reports","Research Center":"Reports","Reports & Downloads":"Reports","Settings":"Settings"}
PAGE_TO_TOP = {"Dashboard":"Dashboard","Prediction":"Prediction","3D Explorer":"3D Explorer","2D Map":"3D Explorer","Historical Event Replay":"3D Explorer","Satellite Intelligence":"Data & Provenance","Explainability":"Explainability","Model Insights":"Explainability","Data & Provenance":"Data & Provenance","Research":"Research","Research Center":"Research","Reports & Downloads":"Research","Settings":"Data & Provenance"}
def _sync_from_top():
    selected = st.session_state["main_navigation"]
    st.session_state["active_page"] = selected
    st.session_state["sidebar_navigation"] = PAGE_TO_SIDEBAR[selected]
    st.session_state["module_navigation"] = "Select a module"
def _sync_from_sidebar():
    selected = SIDEBAR_TO_PAGE[st.session_state["sidebar_navigation"]]
    st.session_state["active_page"] = selected
    st.session_state["main_navigation"] = PAGE_TO_TOP[selected]
    st.session_state["module_navigation"] = "Select a module"

def _sync_from_module():
    selected = MODULE_TO_PAGE[st.session_state["module_navigation"]]
    if selected == "Dashboard":
        return
    st.session_state["active_page"] = selected
    st.session_state["main_navigation"] = PAGE_TO_TOP[selected]
    st.session_state["sidebar_navigation"] = PAGE_TO_SIDEBAR[selected]

def _navigate_to(target):
    st.session_state["active_page"] = target
    st.session_state["main_navigation"] = PAGE_TO_TOP[target]
    st.session_state["sidebar_navigation"] = PAGE_TO_SIDEBAR[target]
    st.session_state["module_navigation"] = "Select a module"
if "main_navigation" not in st.session_state:
    st.session_state["main_navigation"] = "Dashboard"
if "sidebar_navigation" not in st.session_state:
    st.session_state["sidebar_navigation"] = "Overview"
if "active_page" not in st.session_state:
    st.session_state["active_page"] = "Dashboard"
if "module_navigation" not in st.session_state:
    st.session_state["module_navigation"] = "Select a module"
last_updated = pd.to_datetime(metrics["generated_at"]).strftime("%d %b %Y %H:%M")
st.markdown(f'<div class="app-header"><div style="display:flex;align-items:center;gap:10px"><svg width="36" height="32" viewBox="0 0 60 44" aria-hidden="true"><path d="M2 40 20 9l11 19 8-13 19 25Z" fill="#0e7895" stroke="#56d8ed" stroke-width="2"/><path d="m15 18 5-9 6 10-6-3-3 4Zm19 3 5-6 7 10-7-4-3 3Z" fill="#d9f7ff"/></svg><div><h1>Himalayan Flash Flood Risk Prediction</h1><p>AI-Powered Early Warning &amp; Risk Assessment System</p></div></div><div style="display:flex;align-items:center;gap:12px"><span class="app-state"><span style="color:#53d99d">●</span> REAL HISTORICAL DATA</span><span class="app-state">MODEL · SIMULATED</span><span class="app-update">Last updated · {last_updated}</span><span class="profile-icon">◉</span></div></div>', unsafe_allow_html=True)
page_widget = st.radio("Navigation", TOP_NAV, horizontal=True,
    label_visibility="collapsed", key="main_navigation", on_change=_sync_from_top)
page = st.session_state.get("active_page", page_widget)

# --------------------------------------------------------------------------- #
# Sidebar
# --------------------------------------------------------------------------- #
with st.sidebar:
    st.markdown('<div class="dash-kicker">MAIN MENU</div>', unsafe_allow_html=True)
    st.radio("Main Menu", ["Overview", "Risk Prediction", "3D Map", "Model Insights", "Data Sources", "Reports", "Settings"], key="sidebar_navigation", label_visibility="collapsed", on_change=_sync_from_sidebar)
    with st.expander("Additional intelligence modules", expanded=False):
        st.radio("Platform modules", ["Select a module", "2D Map", "Historical Event Replay", "Satellite Intelligence", "Explainable AI", "Research Center", "Reports & Downloads"], key="module_navigation", label_visibility="collapsed", on_change=_sync_from_module)
    st.divider()
    st.markdown('<div class="dash-kicker">PROJECT INFO</div>', unsafe_allow_html=True)
    st.caption("Version · local development build")
    st.caption("Phase · research & validation")
    st.caption("Status · historical data only")
    st.markdown(f"**Model** · {best}")
    st.markdown(f"**Threshold** · {thr:.2f}")
    if metrics["dataset"]["is_synthetic"]:
        st.markdown('<div class="sidebar-data-note"><b>Benchmark only</b><br>Simulated training data · no live warnings.</div>',unsafe_allow_html=True)
    st.caption(f"Model snapshot · {last_updated}")
    st.markdown('<div class="mountain-art"><svg viewBox="0 0 220 92" aria-hidden="true"><path d="M4 85 57 13l33 44 23-30 57 58Z" fill="#0e4662" stroke="#43cce0" stroke-width="2"/><path d="m44 31 13-18 15 21-15-8-7 10Zm53 41 16-45 22 45-20-15-12 13Zm42 13 25-47 44 47Z" fill="#12364c" stroke="#328bab" stroke-width="1.5"/><path d="m106 42 7-16 9 18-9-6-6 7Z" fill="#e1f8ff"/></svg><b>Safer Himalayas, Stronger Tomorrow</b></div>', unsafe_allow_html=True)

# Shared scenario state (used by Prediction + Map tabs)
station_names = stations["location_name"].tolist()
if "station" not in st.session_state:
    st.session_state["station"] = station_names[0]

# =========================================================================== #
# 1. RISK PREDICTION
# =========================================================================== #
if page == "Prediction":
    hero("Flash-Flood Risk Prediction",
         "Enter a hypothetical what-if scenario for a hilly location and the model "
         "This development model was trained on simulated data and does not issue operational warnings.",
         ["Supervised classification", "14 features", f"{best}"])

    left, right = st.columns([1.35, 1.0], gap="large")

    with left:
        st.markdown("##### ðŸ“ Location & forecast window")
        c1, c2, c3 = st.columns([1.5, 1, 1])
        with c1:
            station = st.selectbox("Hilly station", station_names,
                                   index=station_names.index(st.session_state["station"]),
                                   key="station_select")
            if station != st.session_state["station"]:
                st.session_state["station"] = station
                apply_station_defaults(station)
        with c2:
            window = st.selectbox("Window (hours)", WINDOWS, index=2,
                                  help="Lead time being forecast. A 24 h window is "
                                       "easier to satisfy than a 1 h window.")
        with c3:
            month = st.selectbox("Month", list(range(1, 13)), index=6,
                                 format_func=lambda m: pd.Timestamp(2024, m, 1).strftime("%b"),
                                 help="Used for the cyclical seasonality feature.")
        if st.button("Load terrain defaults for this station", width="stretch"):
            apply_station_defaults(station)
            st.rerun()

        st.markdown("##### ðŸŒ§ï¸ Rainfall & soil")
        r1, r2, r3 = st.columns(3)
        with r1:
            rain_i = input_widget(*NUM_INPUTS[0])
        with r2:
            rain_c = input_widget(*NUM_INPUTS[1])
        with r3:
            rain_h = input_widget(*NUM_INPUTS[2])
        s1, s2, s3 = st.columns(3)
        with s1:
            soil = input_widget(*NUM_INPUTS[3])
        with s2:
            temp = input_widget(*NUM_INPUTS[8])
        with s3:
            humid = input_widget(*NUM_INPUTS[9])

        st.markdown("##### â›°ï¸ Terrain & land cover")
        t1, t2, t3 = st.columns(3)
        with t1:
            slope = input_widget(*NUM_INPUTS[4])
        with t2:
            elev = input_widget(*NUM_INPUTS[5])
        with t3:
            river = input_widget(*NUM_INPUTS[6])
        u1, u2, u3 = st.columns(3)
        with u1:
            drain = input_widget(*NUM_INPUTS[7])
        with u2:
            cover = st.selectbox("Land cover", LAND_COVERS, index=0)
        with u3:
            lat = st.number_input("Latitude", -90.0, 90.0,
                                  value=float(st.session_state.get("lat", 30.0)), step=0.01)
            lon = st.number_input("Longitude", -180.0, 180.0,
                                  value=float(st.session_state.get("lon", 79.0)), step=0.01)

    record = {
        "rainfall_intensity_mm_hr": rain_i,
        "cumulative_rainfall_mm": rain_c,
        "prev_rainfall_history_mm": rain_h,
        "soil_moisture_pct": soil,
        "slope_deg": slope,
        "elevation_m": elev,
        "river_proximity_m": river,
        "drainage_density_km_per_km2": drain,
        "temperature_c": temp,
        "humidity_pct": humid,
        "land_cover": cover,
        "prediction_window_hr": int(window),
        "month": int(month),
        "latitude": lat,
        "longitude": lon,
        "location_name": station,
    }
    result = predictor.predict_one(record)
    prob = result["flood_probability"]
    level = result["risk_level"]

    with right:
        st.markdown("##### What-if model output")
        st.plotly_chart(gauge(prob, thr), width="stretch",
                        config={"displayModeBar": False})
        st.markdown(
            f'<div class="binary">MODEL OUTPUT Â· {"FLOOD (1)" if result["prediction"] else "NO FLOOD (0)"}'
            f'</div>&nbsp;&nbsp;{risk_pill(level)}',
            unsafe_allow_html=True)
        st.markdown(
            f'<p class="note"><b>Risk level</b> is a dashboard interpretation of the '
            f'probability (Low &lt; 35%, Moderate 35â€“65%, High â‰¥ 65%). The classifier\'s '
            f'only output is the binary label, produced by comparing '
            f'{prob:.1%} with the tuned threshold {thr:.0%}.</p>',
            unsafe_allow_html=True)
        st.write("")
        st.info(RISK_MESSAGES[level], icon="\u26a0")

        c1, c2 = st.columns(2)
        c1.markdown(card("P(flood in window)", f"{prob:.1%}",
                         f"threshold {thr:.0%} â†’ class {result['prediction']}"),
                    unsafe_allow_html=True)
        c2.markdown(card("Lead time", f"{window} h",
                         f"station Â· {station}"), unsafe_allow_html=True)

        st.markdown("###### Why this score? (local sensitivity)")
        expl = predictor.explain_one(record).head(7)
        bar = go.Figure(go.Bar(
            x=expl["delta_probability"][::-1], y=expl["feature"][::-1],
            orientation="h",
            marker_color=["#b03a2e" if v > 0 else "#1e8449"
                          for v in expl["delta_probability"][::-1]]))
        bar.update_layout(height=230, margin=dict(l=8, r=8, t=6, b=6),
                          xaxis_title="Î” probability vs a typical monsoon day",
                          paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(bar, width="stretch", config={"displayModeBar": False})

    # ---- historical rainfall for the chosen station ----
    if dataset is not None:
        st.divider()
        st.markdown(f"##### ðŸ“ˆ Historical rainfall â€” {station}")
        hist = (dataset.loc[dataset["location_name"] == station]
                .groupby("month")
                .agg(mean_cumulative=("cumulative_rainfall_mm", "mean"),
                     mean_soil=("soil_moisture_pct", "mean"),
                     flood_rate=(TARGET, "mean"),
                     n=(TARGET, "size"))
                .reset_index())
        hist["month_name"] = hist["month"].apply(
            lambda m: pd.Timestamp(2024, m, 1).strftime("%b"))
        fig = go.Figure()
        fig.add_bar(x=hist["month_name"], y=hist["mean_cumulative"],
                    name="Mean cumulative rainfall (mm)", marker_color="#2c7fb8")
        fig.add_scatter(x=hist["month_name"], y=hist["flood_rate"] * 100,
                        name="Observed flood rate (%)", yaxis="y2",
                        mode="lines+markers", line=dict(color="#b03a2e", width=3))
        fig.update_layout(
            height=320, margin=dict(l=10, r=10, t=10, b=10),
            yaxis=dict(title="rainfall (mm)"),
            yaxis2=dict(title="flood rate (%)", overlaying="y", side="right",
                        showgrid=False, range=[0, max(hist["flood_rate"] * 100) * 1.6 + 1]),
            legend=dict(orientation="h", y=1.12),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, width="stretch")

        k1, k2, k3, k4 = st.columns(4)
        loc_hist = dataset[dataset["location_name"] == station]
        k1.markdown(card("Records", f"{len(loc_hist):,}", "station-days in dataset"),
                    unsafe_allow_html=True)
        k2.markdown(card("Observed flood rate", f"{loc_hist[TARGET].mean():.1%}",
                         "in this station's sample"), unsafe_allow_html=True)
        k3.markdown(card("Wettest month",
                         hist.loc[hist['mean_cumulative'].idxmax(), 'month_name'],
                         f"{hist['mean_cumulative'].max():.0f} mm mean"),
                    unsafe_allow_html=True)
        k4.markdown(card("Mean soil moisture",
                         f"{loc_hist['soil_moisture_pct'].mean():.1f}%",
                         "top-layer volumetric"), unsafe_allow_html=True)

# =========================================================================== #
# 2. LOCATION MAP
# =========================================================================== #
elif page == "Dashboard":
    sar = load_sar_cells()
    if sar is None:
        st.error("Historical Sentinel-1 terrain cells are unavailable.")
    else:
        events = sar[["event_id", "event_name"]].drop_duplicates().reset_index(drop=True)
        event_ids = events["event_id"].tolist()
        if st.session_state.get("dash_event") not in event_ids:
            st.session_state["dash_event"] = event_ids[0]
        map_col, risk_col = st.columns([2.25, .84], gap="small")
        with map_col:
            with st.container(border=True):
                title_col, compass_col = st.columns([8,.35])
                with title_col:
                    st.markdown('<div class="map-headline"><div class="dash-title">Himachal Pradesh · 3D terrain</div><span>SRTM elevation · historical SAR evidence</span></div>',unsafe_allow_html=True)
                with compass_col:
                    st.markdown('<div class="compass">N ↑</div>',unsafe_allow_html=True)
                st.markdown('<div style="height:8px"></div>',unsafe_allow_html=True)
                controls=st.columns([1.8,1.35,1.25,1.55])
                controls[0].selectbox("Historical event",event_ids,
                    format_func=lambda val:events.loc[events["event_id"]==val,"event_name"].iloc[0],
                    key="dash_event",label_visibility="collapsed")
                ev_all=sar.loc[sar["event_id"]==st.session_state["dash_event"]].copy()
                dates=sorted(ev_all["observation_date"].dropna().astype(str).unique().tolist())
                if st.session_state.get("sar_selected_date") not in dates:
                    st.session_state["sar_selected_date"]=dates[0]
                controls[1].select_slider("Observation date",options=dates,key="sar_selected_date",label_visibility="collapsed")
                controls[2].radio("View",["3D terrain","2D cells"],horizontal=True,key="terrain_view",label_visibility="collapsed")
                ids=sorted(ev_all["location_id"].unique())
                if st.session_state.get("selected_terrain_cell") not in ids:
                    st.session_state["selected_terrain_cell"]=ids[0]
                controls[3].selectbox("Inspect cell",ids,key="selected_terrain_cell",label_visibility="collapsed")
                ev=ev_all.loc[ev_all["observation_date"].astype(str)==st.session_state["sar_selected_date"]].copy()
                priority={"Rejected":0,"Uncertain":1,"Probable":2,"Confirmed":3}
                ev["_rank"]=ev["sar_label_confidence"].map(priority).fillna(0)
                cells=(ev.sort_values("_rank").groupby("location_id",as_index=False)
                    .agg(latitude=("latitude","mean"),longitude=("longitude","mean"),
                        elevation=("elevation","mean"),slope=("slope","mean"),
                        river_distance=("river_distance","mean"),
                        cumulative_rainfall=("cumulative_rainfall","max"),
                        sar_confidence=("sar_label_confidence","last"),
                        sar_new_water_fraction=("sar_new_water_fraction","max")))
                picked=cells.loc[cells["location_id"]==st.session_state["selected_terrain_cell"]].iloc[0]
                detected=cells[cells["sar_confidence"].isin(["Probable","Confirmed"])]
                if st.session_state["terrain_view"]=="3D terrain":
                    from scipy.spatial import Delaunay
                    from intelligence_pages import local_xy_km
                    terrain_x, terrain_y = local_xy_km(cells["longitude"], cells["latitude"])
                    triangles=Delaunay(pd.DataFrame({"x": terrain_x, "y": terrain_y}).to_numpy()).simplices
                    terrain_z=cells["elevation"]*2.5/1000
                    terrain=go.Figure(go.Mesh3d(x=terrain_x,y=terrain_y,z=terrain_z,
                        customdata=cells[["longitude","latitude","elevation"]].to_numpy(),
                        i=triangles[:,0],j=triangles[:,1],k=triangles[:,2],
                        intensity=cells["elevation"],
                        colorscale=[[0,"#123950"],[.32,"#176680"],[.62,"#258ca0"],[1,"#d7e8c2"]],
                        showscale=True,opacity=.93,name="SRTM-derived elevation",
                        colorbar=dict(title="Elevation<br>m",tickfont=dict(color="#b6cadc")),
                        hovertemplate="Lon %{customdata[0]:.3f}<br>Lat %{customdata[1]:.3f}<br>Elevation %{customdata[2]:.0f} m<extra>Local km display; 2.5x vertical exaggeration</extra>"))
                    detected=cells[cells["sar_confidence"].isin(["Probable","Confirmed"])]
                    if not detected.empty:
                        detected_x, detected_y = local_xy_km(detected["longitude"], detected["latitude"])
                        terrain.add_trace(go.Scatter3d(x=detected_x,y=detected_y,
                            z=detected["elevation"]*2.5/1000+.08,mode="markers",name="Historical SAR detection",
                            marker=dict(size=4,color="#ff6678"),
                            customdata=detected[["sar_confidence","cumulative_rainfall","river_distance","elevation"]],
                            hovertemplate="%{customdata[0]}<br>Rain %{customdata[1]:.1f} mm<br>River %{customdata[2]:.2f} km<br>Elevation %{customdata[3]:.0f} m<extra></extra>"))
                    picked_x, picked_y = local_xy_km(float(picked["longitude"]), float(picked["latitude"]))
                    terrain.add_trace(go.Scatter3d(x=[picked_x],y=[picked_y],
                        z=[picked["elevation"]*2.5/1000+.12],mode="markers",name="Selected cell",
                        marker=dict(size=7,color="#75e8f5",line=dict(color="white",width=1))))
                    terrain.update_layout(height=195,margin=dict(l=0,r=0,t=0,b=0),
                        paper_bgcolor="rgba(0,0,0,0)",scene=dict(bgcolor="#091522",
                        xaxis_title="Easting (km, local)",yaxis_title="Northing (km, local)",zaxis_title="Elevation (m, 2.5x)",
                        aspectratio=dict(x=2.2,y=1.5,z=1.45),camera=dict(eye=dict(x=1.55,y=1.35,z=1.05)),
                        xaxis=dict(gridcolor="#20384a",color="#8ca8bf"),
                        yaxis=dict(gridcolor="#20384a",color="#8ca8bf"),
                        zaxis=dict(gridcolor="#20384a",color="#8ca8bf",title="Elevation (m, 2.5x)",tickvals=[0,2.5,5,7.5,10,12.5,15],ticktext=["0","1,000","2,000","3,000","4,000","5,000","6,000"])),
                        legend=dict(x=.02,y=.02,xanchor="left",yanchor="bottom",font=dict(color="#bed1df"),bgcolor="rgba(8,20,32,.7)"))
                    st.plotly_chart(terrain,width="stretch",config={"scrollZoom":True,"displayModeBar":False})
                else:
                    terrain2=px.scatter_geo(cells,lat="latitude",lon="longitude",color="elevation",
                        hover_name="location_id",hover_data={"elevation":":,.0f","slope":":.1f",
                        "river_distance":":.2f","sar_confidence":True},
                        color_continuous_scale=["#123950","#176680","#258ca0","#d7e8c2"],
                        labels={"elevation":"Elevation (m)"},projection="mercator")
                    if not detected.empty:
                        terrain2.add_scattergeo(lon=detected["longitude"],lat=detected["latitude"],
                            mode="markers",name="Historical SAR detection",marker=dict(size=8,color="#ff6678"))
                    terrain2.add_scattergeo(lon=[picked["longitude"]],lat=[picked["latitude"]],
                        mode="markers",name="Selected cell",marker=dict(size=12,color="white",symbol="circle-open"))
                    terrain2.update_geos(showland=True,landcolor="#091522",showocean=True,
                        oceancolor="#08131e",showcountries=True,countrycolor="#456176")
                    terrain2.update_layout(height=195,margin=dict(l=0,r=0,t=0,b=0),
                        paper_bgcolor="rgba(0,0,0,0)",geo=dict(bgcolor="#091522"),font=dict(color="#c4d6e5"))
                    st.plotly_chart(terrain2,width="stretch",config={"displayModeBar":False})
                st.markdown(f'<div class="dash-meta"><span>Elevation {picked["elevation"]:.0f} m · river {picked["river_distance"]:.2f} km</span><span>Historical · {st.session_state["sar_selected_date"]}</span><span>Flood-risk overlay unavailable</span></div>',unsafe_allow_html=True)

        with risk_col:
            with st.container(border=True):
                st.markdown('<div class="dash-title">Flood Risk Index</div><div class="dash-subtitle">No validated live score</div>',unsafe_allow_html=True)
                risk_gauge=go.Figure(go.Pie(labels=["Very High","High","Moderate","Low","Very Low",""],
                    values=[1,1,1,1,1,5],hole=.68,rotation=180,sort=False,direction="clockwise",
                    marker=dict(colors=["#ed5367","#fa8d48","#f4c252","#46ce9a","#258cb0","rgba(0,0,0,0)"],
                        line=dict(color="#0b192b",width=2)),textinfo="none",hoverinfo="skip"))
                risk_gauge.update_layout(height=116,margin=dict(l=0,r=0,t=0,b=0),
                    showlegend=False,paper_bgcolor="rgba(0,0,0,0)")
                risk_gauge.add_annotation(x=.5,y=.28,text="<b>N/A</b><br><span style='font-size:9px'>LIVE SCORE</span>",
                    showarrow=False,font=dict(size=17,color="#eaf4fb"))
                st.plotly_chart(risk_gauge,width="stretch",config={"displayModeBar":False})
                st.markdown('<div class="dash-meta"><span>Category</span><b>Unavailable</b></div><div class="dash-meta"><span>Confidence</span><b>Not validated</b></div>',unsafe_allow_html=True)
                st.markdown('<div class="dash-alert"><b>Alert inactive</b><br>No validated live rainfall feed or real-trained operational model is connected.</div>',unsafe_allow_html=True)

        mid1,mid2,mid3=st.columns([1.2,.88,1.0],gap="small")
        with mid1:
            with st.container(border=True):
                st.markdown('<div class="dash-title">Risk Trends &amp; Forecast</div><div class="dash-subtitle">Historical rainfall · ERA5-Land archive</div>',unsafe_allow_html=True)
                trend=ev_all.groupby("observation_date",as_index=False).agg(rainfall=("cumulative_rainfall","mean"))
                trend["observation_date"]=pd.to_datetime(trend["observation_date"])
                trend_fig=go.Figure(go.Scatter(x=trend["observation_date"],y=trend["rainfall"],
                    mode="lines+markers",name="Mean rainfall",line=dict(color="#33b9ed",width=2),
                    marker=dict(size=4,color="#73def1")))
                event_marks=ev_all[ev_all["sar_label_confidence"].isin(["Probable","Confirmed"])]
                if not event_marks.empty:
                    marks=event_marks.groupby("observation_date")["cumulative_rainfall"].mean().reset_index()
                    trend_fig.add_scatter(x=pd.to_datetime(marks["observation_date"]),y=marks["cumulative_rainfall"],
                        mode="markers",name="Historical SAR evidence",marker=dict(color="#ff6576",size=8,symbol="diamond"))
                trend_fig.update_layout(height=100,margin=dict(l=4,r=3,t=2,b=0),
                    paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",
                    xaxis=dict(title="",gridcolor="#1c354b",tickfont=dict(size=8)),
                    yaxis=dict(title="mm",gridcolor="#1c354b",tickfont=dict(size=8)),
                    legend=dict(orientation="h",y=1.15,font=dict(size=8)))
                st.plotly_chart(trend_fig,width="stretch",config={"displayModeBar":False})
                st.markdown('<span class="dash-chip">FORECAST UNAVAILABLE · HISTORICAL OBSERVATIONS ONLY</span>',unsafe_allow_html=True)
        with mid2:
            with st.container(border=True):
                st.markdown('<div class="dash-title">Risk Distribution</div><div class="dash-subtitle">SAR evidence status · not risk bands</div>',unsafe_allow_html=True)
                counts=cells["sar_confidence"].value_counts()
                order=["Confirmed","Probable","Uncertain","Rejected"]
                labels=[name for name in order if name in counts.index]
                colors={"Confirmed":"#54dfb5","Probable":"#ff6476","Uncertain":"#ffb84d","Rejected":"#35546d"}
                donut=go.Figure(go.Pie(labels=labels,values=[int(counts[x]) for x in labels],
                    hole=.7,sort=False,marker=dict(colors=[colors[x] for x in labels],
                    line=dict(color="#0b192b",width=2)),textinfo="none",
                    hovertemplate="%{label}: %{value} cells<extra></extra>"))
                donut.update_layout(height=106,margin=dict(l=0,r=0,t=0,b=0),showlegend=True,
                    paper_bgcolor="rgba(0,0,0,0)",legend=dict(font=dict(size=8,color="#c5d9e8"),orientation="h",y=-.12))
                donut.add_annotation(text=f"<b>{len(cells):,}</b><br><span style='font-size:9px'>CELLS</span>",
                    x=.5,y=.5,showarrow=False,font=dict(color="#eef7ff",size=14))
                st.plotly_chart(donut,width="stretch",config={"displayModeBar":False})
        with mid3:
            with st.container(border=True):
                st.markdown('<div class="dash-title">Key Insights</div><div class="dash-subtitle">Selected historical event cells</div>',unsafe_allow_html=True)
                detections=cells[cells["sar_confidence"].isin(["Probable","Confirmed"])]
                st.markdown(f'<div class="dash-insight"><span class="dash-bullet">●</span>{len(detections)} SAR detections on selected date</div>',unsafe_allow_html=True)
                st.markdown(f'<div class="dash-insight"><span class="dash-bullet">●</span>Mean cell rainfall {cells["cumulative_rainfall"].mean():.1f} mm</div>',unsafe_allow_html=True)
                if not detections.empty:
                    st.markdown(f'<div class="dash-insight"><span class="dash-bullet">●</span>Median river distance {detections["river_distance"].median():.2f} km</div>',unsafe_allow_html=True)
                    st.markdown(f'<div class="dash-insight"><span class="dash-bullet">●</span>Detected-cell median elevation {detections["elevation"].median():.0f} m</div>',unsafe_allow_html=True)
                st.caption("Historical labels are evidence, not current flood alerts.")
                st.button("Detailed analysis",key="dashboard_research",width="stretch",on_click=_navigate_to,args=("Research",))

        bot1,bot2,bot3=st.columns([.95,1.08,1.0],gap="small")
        with bot1:
            with st.container(border=True):
                st.markdown('<div class="dash-title">Model Performance</div><div class="dash-subtitle">Synthetic benchmark · held-out test metrics</div>',unsafe_allow_html=True)
                metric_values=[("F1-score",test_best["f1"]),("ROC-AUC",test_best["roc_auc"]),("PR-AUC",test_best["pr_auc"])]
                ring_cols=st.columns(3)
                for col,(label,value) in zip(ring_cols,metric_values):
                    col.markdown(f'<div class="metric-ring" style="--progress:{float(value)*100:.1f}%"><span>{float(value):.2f}</span></div><div class="metric-label">{label}</div>',unsafe_allow_html=True)
                st.button("View details",key="dashboard_model_details",width="stretch",on_click=_navigate_to,args=("Model Insights",))
        with bot2:
            with st.container(border=True):
                st.markdown('<div class="dash-title">Explainable AI</div><div class="dash-subtitle">SHAP summary · simulation-trained model</div>',unsafe_allow_html=True)
                shap_path=FIGURES_DIR/"18_shap_summary.png"
                if shap_path.exists():
                    st.image(str(shap_path),width=220)
                else:
                    st.caption("SHAP summary figure unavailable.")
                st.button("View SHAP",key="dashboard_shap",width="stretch",on_click=_navigate_to,args=("Explainability",))
        with bot3:
            with st.container(border=True):
                st.markdown('<div class="dash-title">Data Sources</div><div class="dash-subtitle">Verified local project sources</div>',unsafe_allow_html=True)
                multi_meta=json.loads((ROOT/"data"/"processed"/"multi_event_summary.json").read_text(encoding="utf-8"))
                sar_meta=json.loads((ROOT/"data"/"processed"/"third_event_meta.json").read_text(encoding="utf-8"))
                gfd_events=len(multi_meta["events"]); sar_events=len(sar_meta["events"])
                coverage=sum(float(e.get("grid_coverage_event_pct",0)) for e in sar_meta["events"])/max(1,sar_events)
                st.markdown(f'<span class="source-pill">GFD/DFO · {gfd_events} events</span><span class="source-pill">Sentinel-1 · {sar_events} probable events</span>',unsafe_allow_html=True)
                st.markdown(f'<div class="dash-meta"><span>{multi_meta["events"][0]["cells"]} GFD cells/event</span><b>{coverage:.1f}% SAR coverage</b></div>',unsafe_allow_html=True)
                st.markdown('<div style="height:20px"></div>',unsafe_allow_html=True)
                st.button("View provenance",key="dashboard_provenance",width="stretch",on_click=_navigate_to,args=("Data & Provenance",))
                st.caption("Historical snapshots; no live feeds.")

elif page in {"2D Map", "Historical Event Replay", "Satellite Intelligence",
              "Data & Provenance", "Research", "Research Center", "Reports & Downloads"}:
    from intelligence_pages import render_platform_page
    render_platform_page(page, metrics)

elif page == "3D Explorer":
    hero("Himachal Pradesh · 3D Terrain Explorer",
         "Interactive terrain from SRTM-derived cell elevations, with observed Sentinel-1 flood detections for the selected 2023 event.",
         ["SRTM-derived elevation", "Sentinel-1 RTC", "Historical observation"])
    sar = load_sar_cells()
    if sar is None:
        st.warning("Terrain event cells are unavailable in this checkout.")
    else:
        event_names = sar[["event_id", "event_name"]].drop_duplicates()
        selected = st.selectbox("Historical event", event_names["event_id"].tolist(),
            format_func=lambda value: event_names.loc[event_names["event_id"] == value, "event_name"].iloc[0])
        ev = sar.loc[sar["event_id"] == selected].copy()
        dates = sorted(ev["observation_date"].dropna().astype(str).unique().tolist())
        if not dates:
            st.info("No dated observations are available for this event.")
            st.stop()
        if st.session_state.get("sar_selected_date") not in dates:
            st.session_state["sar_selected_date"] = dates[0]
        saved_date = st.session_state["sar_selected_date"]
        if st.button("Next event date"):
            date_index = dates.index(saved_date)
            st.session_state["sar_selected_date"] = dates[(date_index + 1) % len(dates)]
            st.rerun()
        selected_date = st.select_slider("Historical observation date", options=dates,
            key="sar_selected_date",label_visibility="collapsed")
        ev = ev.loc[ev["observation_date"].astype(str) == selected_date].copy()
        priority = {"Rejected": 0, "Uncertain": 1, "Probable": 2, "Confirmed": 3}
        ev["_confidence_rank"] = ev["sar_label_confidence"].map(priority).fillna(0)
        cells = (ev.sort_values("_confidence_rank").groupby("location_id", as_index=False)
            .agg(latitude=("latitude", "mean"), longitude=("longitude", "mean"),
                 elevation=("elevation", "mean"), slope=("slope", "mean"),
                 river_distance=("river_distance", "mean"),
                 cumulative_rainfall=("cumulative_rainfall", "max"),
                 sar_confidence=("sar_label_confidence", "last"),
                 flood_extent_label=("flood_extent_label", "max"),
                 sar_new_water_fraction=("sar_new_water_fraction", "max"),
                 observation_date=("observation_date", "max")))
        map_view = st.radio("Terrain view", ["3D terrain", "2D cells"],
            horizontal=True, key="terrain_view")
        show_terrain = st.checkbox("Show elevation surface", value=True, key="terrain_layer")
        show_sar = st.checkbox("Show Sentinel-1 detections", value=True, key="sar_layer")
        show_rivers = st.checkbox("Show HydroRIVERS network", value=True, key="explorer_rivers")
        show_boundary = st.checkbox("Show Himachal boundary in 2D", value=True, key="explorer_boundary")
        selected_cell = st.selectbox("Inspect terrain cell", cells["location_id"].tolist(), key="selected_terrain_cell",label_visibility="collapsed")
        picked = cells.loc[cells["location_id"] == selected_cell].iloc[0]
        from intelligence_pages import local_xy_km
        terrain_x, terrain_y = local_xy_km(cells["longitude"], cells["latitude"])
        terrain_z = cells["elevation"] * 2.5 / 1000
        fig3 = go.Figure()
        if show_terrain:
            from scipy.spatial import Delaunay
            triangles = Delaunay(pd.DataFrame({"x": terrain_x, "y": terrain_y}).to_numpy()).simplices
            fig3.add_trace(go.Mesh3d(
                x=terrain_x, y=terrain_y, z=terrain_z,
                i=triangles[:, 0], j=triangles[:, 1], k=triangles[:, 2],
                customdata=cells[["longitude", "latitude", "elevation"]].to_numpy(),
                intensity=cells["elevation"], colorscale=[[0, "#123a50"], [.35, "#16738a"],
                    [.65, "#41b9c5"], [1, "#d7e8c2"]], showscale=True, opacity=.94,
                colorbar=dict(title="Elevation<br>m", tickfont=dict(color="#b6cadc")),
                name="SRTM-derived terrain",
                hovertemplate="Lon %{customdata[0]:.3f}<br>Lat %{customdata[1]:.3f}<br>Elevation %{customdata[2]:.0f} m<extra>Local km display; 2.5x vertical exaggeration</extra>"))
        observed = cells[cells["sar_confidence"].isin(["Probable", "Confirmed"])] if show_sar else cells.iloc[0:0]
        if not observed.empty:
            observed_x, observed_y = local_xy_km(observed["longitude"], observed["latitude"])
            fig3.add_trace(go.Scatter3d(
                x=observed_x, y=observed_y, z=observed["elevation"] * 2.5 / 1000 + .035,
                mode="markers", name="Sentinel-1 probable detections",
                marker=dict(size=5, color="#ff6b78", line=dict(color="#ffe0e2", width=1)),
                customdata=observed[["sar_confidence", "cumulative_rainfall",
                    "river_distance", "sar_new_water_fraction", "observation_date"]],
                hovertemplate="Confidence %{customdata[0]}<br>Rain %{customdata[1]:.1f} mm<br>River distance %{customdata[2]:.2f} km<br>New-water fraction %{customdata[3]:.3f}<br>Date %{customdata[4]}<extra></extra>"))
        if show_rivers:
            from intelligence_pages import load_rivers
            from scipy.spatial import cKDTree
            network = load_rivers()
            candidates = [r for r in network if int(r.get("order", 1)) >= 2]
            if not candidates:
                candidates = network
            stride = max(1, len(candidates) // 1500)
            points, line_lon, line_lat, line_z = [], [], [], []
            lon_min, lon_max = cells["longitude"].min() - .12, cells["longitude"].max() + .12
            lat_min, lat_max = cells["latitude"].min() - .12, cells["latitude"].max() + .12
            for river_feature in candidates[::stride]:
                segment = [(float(x), float(y)) for x, y in river_feature.get("points", [])]
                if len(segment) < 2:
                    continue
                if not any(lon_min <= x <= lon_max and lat_min <= y <= lat_max for x, y in segment):
                    continue
                points.extend(segment)
                line_lon.extend(point[0] for point in segment); line_lon.append(None)
                line_lat.extend(point[1] for point in segment); line_lat.append(None)
                line_z.extend([0.0] * len(segment)); line_z.append(None)
            if points:
                cell_x, cell_y = local_xy_km(cells["longitude"], cells["latitude"])
                river_points = pd.DataFrame(points, columns=["longitude", "latitude"])
                river_x, river_y = local_xy_km(river_points["longitude"], river_points["latitude"])
                tree = cKDTree(pd.DataFrame({"x": cell_x, "y": cell_y}).to_numpy())
                _, nearest = tree.query(pd.DataFrame({"x": river_x, "y": river_y}).to_numpy())
                approx_z = (cells["elevation"].to_numpy()[nearest] * 2.5 / 1000 + .018).tolist()
                cursor = 0
                for i, value in enumerate(line_z):
                    if value is not None:
                        line_z[i] = approx_z[cursor]; cursor += 1
                line_x = [None if value is None else local_xy_km(float(value), 31.7)[0] for value in line_lon]
                line_y = [None if value is None else local_xy_km(77.2, float(value))[1] for value in line_lat]
                fig3.add_trace(go.Scatter3d(x=line_x, y=line_y, z=line_z,
                    mode="lines", name="HydroRIVERS · approximate terrain drape",
                    line=dict(color="#43d6ee", width=3), hoverinfo="skip"))
        fig3.update_layout(height=650, margin=dict(l=0,r=0,t=8,b=0),
            paper_bgcolor="#091522", plot_bgcolor="#091522",
            scene=dict(bgcolor="#091522", xaxis_title="Easting (km, local)", yaxis_title="Northing (km, local)",
                zaxis_title="Elevation (m, 2.5x)", aspectratio=dict(x=1.25,y=1,z=.62),
                xaxis=dict(gridcolor="#20384a", color="#8ca8bf"),
                yaxis=dict(gridcolor="#20384a", color="#8ca8bf"),
                zaxis=dict(gridcolor="#20384a", color="#8ca8bf", tickvals=[0,2.5,5,7.5,10,12.5,15],
                    ticktext=["0","1,000","2,000","3,000","4,000","5,000","6,000"])),
            legend=dict(font=dict(color="#c4d6e5"), bgcolor="rgba(9,21,34,.8)"))
        if map_view == "2D cells":
            fig2 = px.scatter_geo(cells, lat="latitude", lon="longitude", color="elevation",
                hover_name="location_id", hover_data={"elevation": ":,.0f", "slope": ":.1f",
                    "river_distance": ":.2f", "sar_confidence": True},
                color_continuous_scale=["#123a50", "#16738a", "#41b9c5", "#d7e8c2"],
                labels={"elevation": "Elevation (m)"}, projection="mercator")
            from intelligence_pages import _add_boundary, _add_rivers
            if show_rivers:
                _add_rivers(fig2)
            if show_boundary:
                _add_boundary(fig2)
            if not observed.empty:
                fig2.add_scattergeo(lon=observed["longitude"], lat=observed["latitude"],
                    mode="markers", name="Probable SAR detections",
                    marker=dict(size=9, color="#ff6b78", line=dict(color="#ffe0e2", width=1)))
            fig2.add_scattergeo(lon=[picked["longitude"]], lat=[picked["latitude"]],
                mode="markers", name="Selected cell",
                marker=dict(size=13, color="#ffffff", symbol="circle-open",
                    line=dict(width=2, color="#ffffff")))
            fig2.update_geos(showland=True, landcolor="#091522", showocean=True,
                oceancolor="#08131e", showcountries=True, countrycolor="#456176",
                lataxis_gridcolor="#20384a", lonaxis_gridcolor="#20384a")
            fig2.update_layout(height=650, margin=dict(l=0,r=0,t=8,b=0),
                paper_bgcolor="#091522", geo=dict(bgcolor="#091522"),
                font=dict(color="#c4d6e5"))
            st.plotly_chart(fig2, width="stretch")
        else:
            picked_x, picked_y = local_xy_km(float(picked["longitude"]), float(picked["latitude"]))
            fig3.add_trace(go.Scatter3d(x=[picked_x], y=[picked_y],
                z=[picked["elevation"] * 2.5 / 1000 + .045], mode="markers", name="Selected cell",
                marker=dict(size=7, color="#ffffff", symbol="circle")))
            st.plotly_chart(fig3, width="stretch", config={"scrollZoom": True})
        x1, x2, x3, x4 = st.columns(4)
        x1.metric("Elevation", f"{picked['elevation']:.0f} m")
        x2.metric("River distance", f"{picked['river_distance']:.2f} km")
        x3.metric("Rainfall", f"{picked['cumulative_rainfall']:.1f} mm")
        x4.metric("SAR status", str(picked["sar_confidence"]))
        a, b, c = st.columns(3)
        a.markdown(card("Terrain cells", f"{len(cells):,}", "event grid cells with measured elevation"), unsafe_allow_html=True)
        b.markdown(card("Probable SAR cells", f"{len(observed):,}", "historical detections; not current alerts"), unsafe_allow_html=True)
        c.markdown(card("Detection dates", f"{ev['observation_date'].nunique()}", "event-window observations"), unsafe_allow_html=True)
        st.caption("Terrain heights are cell summaries sampled from AWS Terrarium SRTM-derived tiles. The surface is triangulated between observed cell centres for display. Sentinel-1 classifications are historical and include coverage/mask limitations; rejected or unobserved cells are not evidence of dry conditions. No live warning or forecast is implied.")
# =========================================================================== #
# 3. MODEL PERFORMANCE
# =========================================================================== #
elif page == "Model Insights":
    hero("Model Performance",
         f"{metrics['dataset']['rows_total']:,} samples Â· "
         f"{metrics['dataset']['rows_test']:,} held-out test rows Â· "
         f"{len(metrics['test'])} algorithms compared",
         ["Held-out test set", f"{metrics['experiment']['cv_folds']}-fold CV",
          "Recall-first"])

    if metrics["dataset"]["is_synthetic"]:
        st.warning("These evaluation metrics come from a simulated dataset. They measure the experiment pipeline and are not real-world forecast skill.")

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.markdown(card("Best model", best.split("(")[0].strip(),
                     f"threshold {thr:.2f}"), unsafe_allow_html=True)
    k2.markdown(card("Recall", f"{test_best['recall']:.3f}",
                     f"FN rate {test_best['false_negative_rate']:.3f}"), unsafe_allow_html=True)
    k3.markdown(card("Precision", f"{test_best['precision']:.3f}",
                     f"F1 {test_best['f1']:.3f}"), unsafe_allow_html=True)
    k4.markdown(card("ROC-AUC", f"{test_best['roc_auc']:.3f}",
                     f"PR-AUC {test_best['pr_auc']:.3f}"), unsafe_allow_html=True)
    k5.markdown(card("Errors", f"{test_best['fn']} FN",
                     f"{test_best['fp']} false alarms"), unsafe_allow_html=True)

    st.divider()
    st.markdown("##### Algorithm comparison (held-out test set)")
    comparison = pd.DataFrame(metrics["comparison"])
    st.dataframe(
        comparison.style
        .background_gradient(subset=["recall", "f1", "roc_auc", "composite_score"], cmap="Greens")
        .background_gradient(subset=["false_negative_rate"], cmap="Reds")
        .format({c: "{:.3f}" for c in ["accuracy", "precision", "recall", "f1",
                                       "roc_auc", "pr_auc", "false_negative_rate",
                                       "composite_score", "cv_roc_auc"]}),
        width="stretch", hide_index=True, height=330)
    st.markdown('<p class="note">Ranking uses '
                '<code>0.40Â·recall + 0.25Â·F1 + 0.25Â·ROC-AUC + 0.10Â·precision</code>. '
                'Accuracy is shown for completeness only: with ~19% positives, always '
                'predicting â€œno floodâ€ already scores ~81%.</p>', unsafe_allow_html=True)

    tab1, tab2, tab3, tab4 = st.tabs(["Confusion matrix", "ROC & PR curves",
                                      "Threshold choice", "Lead-time evaluation"])
    with tab1:
        img = FIGURES_DIR / "10_confusion_matrix.png"
        if img.exists():
            st.image(str(img), width=520,
                     caption=f"{best} at the tuned threshold {thr:.2f}")
        cm = pd.DataFrame(
            [[test_best["tn"], test_best["fp"]], [test_best["fn"], test_best["tp"]]],
            index=["Actual: no flood", "Actual: flood"],
            columns=["Predicted: no flood", "Predicted: flood"])
        st.dataframe(cm, width="stretch")
        st.markdown(f"**False negatives = {test_best['fn']}** missed floods out of "
                    f"{test_best['positives']} real ones in the test set. "
                    f"That is the number this project is built to minimise.")
    with tab2:
        c1, c2 = st.columns(2)
        for col, name, cap in [(c1, "11_roc_curves.png", "ROC curves"),
                               (c2, "12_pr_curves.png", "Precision-Recall curves")]:
            p = FIGURES_DIR / name
            if p.exists():
                col.image(str(p), caption=cap, width="stretch")
    with tab3:
        p = FIGURES_DIR / "13_threshold_analysis.png"
        if p.exists():
            st.image(str(p), width=620,
                     caption="Lowering the threshold trades precision for recall")
        st.markdown(f"The stored threshold **{thr:.2f}** maximises Fâ‚‚ (recall weighted "
                    f"twice as heavily as precision) on out-of-fold training "
                    f"predictions, so the test set was never used to pick it.")
    with tab4:
        p = FIGURES_DIR / "15_lead_time.png"
        if p.exists():
            st.image(str(p), width=620)
        lead = pd.DataFrame(metrics["lead_time"])
        if not lead.empty:
            st.dataframe(lead.style.format({
                "recall": "{:.3f}", "precision": "{:.3f}", "f1": "{:.3f}",
                "roc_auc": "{:.3f}", "false_negative_rate": "{:.3f}"}),
                width="stretch", hide_index=True)
            st.markdown('<p class="note">Skill per forecast window. If recall collapses at '
                        '24 h, the system is only trustworthy at short lead times â€” an '
                        'important, honest limitation.</p>', unsafe_allow_html=True)

# =========================================================================== #
# 4. EXPLAINABILITY
# =========================================================================== #
elif page == "Explainability":
    hero("Feature Importance & Explainability",
         "Why does the model behave the way it does? Three independent methods, "
         "plus a per-prediction explanation.",
         ["Native importance", "Permutation", "SHAP"])

    if metrics["dataset"].get("is_synthetic"):
        st.warning("These explanations describe the saved synthetic benchmark model only. They are not explanations of a real flood event or a real-data-trained model.")

    c1, c2, c3 = st.columns(3)
    method = metrics.get("feature_importance_method", "unavailable")
    with c1:
        st.markdown("##### 1 Â· Global ranking")
        st.caption(f"Method: **{method}**. Impurity decrease is the model's own view; "
                   "permutation (AUC drop) is used when the winner has no native "
                   "importance, so the panel is never empty.")
        fi = pd.DataFrame(metrics.get("feature_importance", []))
        if not fi.empty:
            fig = go.Figure(go.Bar(x=fi["importance"][::-1], y=fi["feature"][::-1],
                                   orientation="h", marker_color="#134e5e"))
            fig.update_layout(height=420, margin=dict(l=6, r=6, t=6, b=6),
                              xaxis_title="relative importance",
                              paper_bgcolor="rgba(0,0,0,0)",
                              plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, width="stretch",
                            config={"displayModeBar": False})
    with c2:
        st.markdown("##### 2 Â· Permutation importance")
        st.caption("Drop in ROC-AUC when a column is shuffled on held-out data. "
                   "Model-agnostic and measures real predictive value.")
        p = FIGURES_DIR / "17_permutation_importance.png"
        if p.exists():
            st.image(str(p), width="stretch")
        else:
            st.info("Figure not generated in this run.")
    with c3:
        st.markdown("##### 3 Â· SHAP")
        st.caption(f"Method: **{metrics.get('shap_method', 'unavailable')}**. Shapley "
                   "values give each feature's contribution to each individual "
                   "prediction.")
        p = FIGURES_DIR / "18_shap_summary.png"
        if p.exists():
            st.image(str(p), width="stretch")
        else:
            st.info("SHAP figure not available for this run (needs the `shap` package).")

    st.divider()
    st.markdown("##### Reading it together")
    st.markdown(
        "- Rainfall terms (intensity, cumulative, 7-day history) and soil moisture "
        "should dominate â€” that is the physical expectation.\n"
        "- Terrain features (slope, river proximity, drainage density) act as "
        "**multipliers**: they matter most when rainfall is already high.\n"
        "- If a terrain or location feature outranks rainfall, suspect leakage or "
        "that the model is memorising stations rather than learning hydrology.\n"
        "- Permutation importance lower than native importance usually means the "
        "model has a redundant substitute for that feature.")

    if dataset is not None:
        st.divider()
        st.markdown("##### Per-feature relationship with the label")
        pick = st.selectbox("Feature", [
            "rainfall_intensity_mm_hr", "cumulative_rainfall_mm", "soil_moisture_pct",
            "slope_deg", "river_proximity_m", "prev_rainfall_history_mm",
            "drainage_density_km_per_km2"], index=1)
        sub = dataset[[pick, TARGET]].dropna()
        sub["bin"] = pd.qcut(sub[pick], 20, duplicates="drop")
        curve = sub.groupby("bin", observed=True).agg(
            x=(pick, "mean"), rate=(TARGET, "mean"), n=(TARGET, "size")).reset_index()
        fig = px.line(curve, x="x", y="rate", markers=True,
                      labels={"x": pick, "rate": "observed flood rate"})
        fig.update_traces(line=dict(color="#b03a2e", width=3))
        fig.update_layout(height=330, yaxis_tickformat=".0%",
                          paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                          margin=dict(l=8, r=8, t=8, b=8))
        st.plotly_chart(fig, width="stretch")

# =========================================================================== #
# 5. ABOUT & DATA
# =========================================================================== #
elif page == "Settings":
    hero("Settings", "Local interface and data-status information.",
         ["No alert dispatch", "Historical datasets", "Local only"])
    st.warning("Operational alerts are disabled: no validated live rainfall feed or real-trained operational model is connected.")
    st.markdown("#### Current model policy")
    st.write(f"Tuned decision threshold: {thr:.2f}")
    st.caption("The saved threshold comes from the existing training pipeline. This screen does not send alerts or modify the trained model.")
    st.markdown("#### Retrospective evidence threshold")
    from intelligence_pages import load_meta
    event_meta = load_meta().get("events", [])
    if event_meta:
        selected_event = st.selectbox("Historical Sentinel-1 event", [e["event_id"] for e in event_meta], key="settings_event")
        threshold = st.slider("Minimum probable/confirmed event cells", 1, 100, 8, key="settings_evidence_threshold")
        event_row = next(e for e in event_meta if e["event_id"] == selected_event)
        observed = int(event_row.get("positive_cells", 0))
        if observed >= threshold:
            st.info(f"Retrospective threshold met: {observed} event-level evidence cells versus configured threshold {threshold}.")
        else:
            st.success(f"Retrospective threshold not met: {observed} event-level evidence cells versus configured threshold {threshold}.")
        st.caption("This is a configurable historical comparison only. It does not create an operational alert or notification.")
    st.markdown("#### Future sensor integration")
    st.caption("No IoT rainfall or river-level telemetry is connected. A future adapter would need authenticated ingestion, quality checks, timestamps, sensor-location metadata and a validated model gate.")
else:
    hero("About, Data Provenance & Reproducibility",
         "What this system is, what data it learned from, and how to rebuild it.",
         ["SIH 2026 Â· SIH26192", "Scikit-learn", "Open datasets"])

    st.markdown("#### âš ï¸ Data provenance â€” read this first")
    if metrics["dataset"]["is_synthetic"]:
        st.error(
            "**The bundled dataset is SIMULATED.** Every row was produced by a "
            "physics-informed generator (`src/floodrisk/data_generation.py`) and is "
            "stamped `is_synthetic = 1`, `data_source = PHYSICS-INFORMED SIMULATION`.\n\n"
            "The metrics on the *Model Performance* tab therefore measure the "
            "**pipeline**, not real-world forecast skill. Do not quote them as evidence "
            "that the system predicts real floods. To obtain genuine skill, merge the "
            "public datasets listed in `docs/PROVENANCE.md` and retrain â€” the code needs "
            "no changes, only a CSV with the same schema.")
    else:
        st.success(f"This run was trained on real data: {metrics['dataset']['source']}.")

    c1, c2 = st.columns([1.1, 1])
    with c1:
        st.markdown("#### Data present in this project")
        st.markdown(
            "| Source | Project evidence | Status / limitation |\n|---|---|---|\n"
            "| Global Flood Database / DFO | data/raw/real/gfd/; event-derived labels in processed tables | Historical event windows; some event coverage is broad and caveated |\n"
            "| ERA5-Land via Open-Meteo archive | Rain and meteorological fields in multi_event_dataset.csv | Historical reanalysis, not live weather |\n"
            "| SRTM-derived AWS Terrarium | Cell elevation and slope fields; used in the 3D terrain view | Sampled cell summaries, not a continuous high-resolution DEM |\n"
            "| HydroSHEDS HydroRIVERS v10 | River distance / drainage fields and cached shapefile | Static river network |\n"
            "| Sentinel-1 RTC | third_event_dataset.csv and coverage reports for July/August 2023 | Two probable events; no event is confirmed by a second independent extent product |\n"
            "| IMD reports | Referenced in event-context notes and validation reports | No gridded IMD rainfall series is bundled |")
        st.caption("GPM IMERG, ESA CCI soil moisture, ESA WorldCover and a configured CDS API feed are not present as local datasets in this checkout.")
    with c2:
        st.markdown("#### Reproduce in four commands")
        st.code("python -m venv .venv\n"
                ".venv\\Scripts\\activate          # Windows\n"
                "pip install -r requirements.txt\n\n"
                "python scripts/build_dataset.py --rows-per-location 1200\n"
                "python scripts/run_eda.py\n"
                "python scripts/run_training.py\n"
                "streamlit run app/streamlit_app.py", language="bash")
        st.markdown("#### Model card")
        st.markdown(
            f"- **Task** Â· binary classification of flash flood within a lead-time window\n"
            f"- **Best model** Â· {best}\n"
            f"- **Features** Â· 13 raw + 7 engineered + 1 categorical\n"
            f"- **Training rows** Â· {metrics['dataset']['rows_train']:,} "
            f"(test {metrics['dataset']['rows_test']:,})\n"
            f"- **Threshold** Â· {thr:.2f} (max-Fâ‚‚ on out-of-fold data)\n"
            f"- **Random seed** Â· {metrics['experiment']['random_state']}")

    st.divider()
    st.markdown("#### Download center")
    download_items = [
        ("Real event dataset", ROOT / "data" / "processed" / "multi_event_dataset.csv", "text/csv"),
        ("Sentinel-1 event dataset", ROOT / "data" / "processed" / "third_event_dataset.csv", "text/csv"),
        ("Model evaluation metrics", METRICS_PATH, "application/json"),
        ("Project report", ROOT / "reports" / "PROJECT_REPORT.md", "text/markdown"),
    ]
    download_cols = st.columns(4)
    for download_col, (label, file_path, mime) in zip(download_cols, download_items):
        if file_path.exists():
            download_col.download_button(label, data=file_path.read_bytes(),
                file_name=file_path.name, mime=mime, width="stretch")

    st.markdown("#### Limitations (state these in the viva)")
    st.markdown(
        "1. **Simulated data** â€” the headline caveat. Real skill is unproven until a "
        "real merge is done.\n"
        "2. **Label scarcity** â€” recorded flood events are far rarer than rainy days, so "
        "positives come from event catalogues and negatives are sampled quiet days; label "
        "noise is therefore substantial.\n"
        "3. **Station-level, not pixel-level** â€” 14 hilly stations, not a fine grid.\n"
        "4. **Static terrain** â€” slope/elevation do not change, so they cannot explain "
        "event-to-event variation on their own.\n"
        "5. **No hydrological routing** â€” the model does not simulate water movement "
        "downstream; it is a statistical early-warning aid, not a flood-forecasting "
        "model like HEC-HMS or MIKE.\n"
        "6. **Risk bands are arbitrary** â€” Low/Moderate/High cut-points are a UI choice "
        "and should be calibrated with disaster-management stakeholders.")

    if dataset is not None:
        with st.expander("Preview the cleaned dataset"):
            st.dataframe(dataset.head(60), width="stretch", height=300)






















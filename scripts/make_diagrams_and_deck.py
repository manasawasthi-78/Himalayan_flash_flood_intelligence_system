"""Generate the architecture diagram, the data-flow diagram and the slide deck.

    python scripts/make_diagrams_and_deck.py

Outputs
-------
reports/figures/19_system_architecture.png
reports/figures/20_data_flow_diagram.png
reports/presentation/Flash_Flood_Risk_Presentation.pptx
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

from floodrisk.config import FIGURES_DIR, METRICS_PATH, REPORTS_DIR  # noqa: E402
from floodrisk.style import save  # noqa: E402

NAVY = "#0b2545"
TEAL = "#134e5e"
GREEN = "#1b6b63"
AMBER = "#d68910"
GREY = "#eef2f6"
TEXT = "#1c2b36"


# --------------------------------------------------------------------------- #
# Diagram primitives
# --------------------------------------------------------------------------- #
def box(ax, x, y, w, h, text, color=GREY, edge=TEAL, fontsize=8.5, bold=False,
        text_color=TEXT):
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                                boxstyle="round,pad=0.010,rounding_size=0.018",
                                linewidth=1.1, edgecolor=edge, facecolor=color))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fontsize,
            color=text_color, fontweight="bold" if bold else "normal",
            linespacing=1.35)


def arrow(ax, p1, p2, color=NAVY, lw=1.2, rad=0.0, ls="-"):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=10,
                                 linewidth=lw, color=color, linestyle=ls,
                                 connectionstyle=f"arc3,rad={rad}",
                                 shrinkA=1.5, shrinkB=1.5))


def architecture() -> str:
    fig, ax = plt.subplots(figsize=(12.6, 7.4))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    ax.set_title("System Architecture — Flash-Flood Risk Prediction for Hilly Terrain",
                 fontsize=13, fontweight="bold", pad=12)

    ax.text(0.012, 0.952, "1 · DATA SOURCES (public, citable)", fontsize=9,
            fontweight="bold", color=TEAL)
    sources = [
        ("IMD 0.25°\ngridded rainfall", 0.012, "#e8f1f2", "#8fb3b6"),
        ("NASA GPM\nIMERG 30-min", 0.152, "#e8f1f2", "#8fb3b6"),
        ("C3S / ESA CCI\nsoil moisture", 0.292, "#e8f1f2", "#8fb3b6"),
        ("SRTM / Copernicus\nDEM → slope", 0.432, "#e8f1f2", "#8fb3b6"),
        ("HydroSHEDS\nriver network", 0.572, "#e8f1f2", "#8fb3b6"),
        ("ESA WorldCover\nland cover", 0.712, "#e8f1f2", "#8fb3b6"),
        ("DFO / GFD\nflood events", 0.852, "#fdecea", "#e6a49d"),
    ]
    for label, x, fill, edge in sources:
        box(ax, x, 0.855, 0.132, 0.080, label, color=fill, edge=edge, fontsize=7.2)

    ax.text(0.012, 0.802, "2 · DATA LAYER", fontsize=9, fontweight="bold", color=TEAL)
    box(ax, 0.012, 0.705, 0.235, 0.080,
        "data/raw/flood_risk_raw.csv\n(as delivered, dirty)", color="#fff8e6",
        edge=AMBER, fontsize=7.6)
    box(ax, 0.262, 0.705, 0.235, 0.080,
        "preprocessing.py\nclean · bounds · dedupe · types", color="#fff8e6",
        edge=AMBER, fontsize=7.6)
    box(ax, 0.512, 0.705, 0.235, 0.080,
        "data/processed/\nflood_risk_clean.csv", color="#eafaf1", edge=GREEN,
        fontsize=7.6)
    box(ax, 0.762, 0.705, 0.222, 0.080,
        "data_sources.py\nmerge recipe + schema audit", color="#eafaf1", edge=GREEN,
        fontsize=7.6)

    ax.text(0.012, 0.652, "3 · MODELLING PIPELINE (one scikit-learn Pipeline)",
            fontsize=9, fontweight="bold", color=TEAL)
    box(ax, 0.012, 0.550, 0.180, 0.085, "features.py\nengineering\n(7 derived)",
        fontsize=7.6)
    box(ax, 0.205, 0.550, 0.180, 0.085, "imputer +\nscaler +\none-hot", fontsize=7.6)
    box(ax, 0.398, 0.550, 0.290, 0.085,
        "7 classifiers · 5-fold CV · GridSearchCV\nLogReg · DT · RF · SVM · KNN · GB · XGB",
        color="#e8eef6", edge=NAVY, fontsize=7.2)
    box(ax, 0.702, 0.550, 0.137, 0.085, "threshold\n(F₂ on OOF)", fontsize=7.6)
    box(ax, 0.852, 0.550, 0.132, 0.085, "evaluate.py\nmetrics + errors", fontsize=7.6)

    ax.text(0.012, 0.497, "4 · PERSISTED ARTEFACTS", fontsize=9, fontweight="bold",
            color=TEAL)
    box(ax, 0.012, 0.397, 0.230, 0.080,
        "models/flood_risk_pipeline.joblib\nPipeline + threshold", color="#e8eef6",
        edge=NAVY, fontsize=7.4)
    box(ax, 0.258, 0.397, 0.230, 0.080,
        "models/metrics.json\ncomparison · lead time · FN", color="#e8eef6",
        edge=NAVY, fontsize=7.4)
    box(ax, 0.504, 0.397, 0.230, 0.080,
        "reports/figures/*.png\nEDA · ROC · importance", color="#e8eef6",
        edge=NAVY, fontsize=7.4)
    box(ax, 0.750, 0.397, 0.234, 0.080, "predict.py\nFloodRiskPredictor",
        color="#e8eef6", edge=NAVY, fontsize=7.4)

    ax.text(0.012, 0.345, "5 · PRESENTATION LAYER", fontsize=9, fontweight="bold",
            color=TEAL)
    box(ax, 0.012, 0.215, 0.180, 0.095,
        "Risk Prediction\ninputs → P(flood)\nLow / Moderate / High", color="#eafaf1",
        edge=GREEN, fontsize=7.6)
    box(ax, 0.205, 0.215, 0.180, 0.095,
        "Location Map\nbatch inference\nacross stations", color="#eafaf1",
        edge=GREEN, fontsize=7.6)
    box(ax, 0.398, 0.215, 0.180, 0.095,
        "Model Performance\ncomparison · ROC\nconfusion matrix", color="#eafaf1",
        edge=GREEN, fontsize=7.6)
    box(ax, 0.591, 0.215, 0.180, 0.095,
        "Explainability\nnative · permutation\nSHAP", color="#eafaf1",
        edge=GREEN, fontsize=7.6)
    box(ax, 0.784, 0.215, 0.200, 0.095, "streamlit_app.py\n(Plotly, 5 tabs)",
        color="#e8eef6", edge=NAVY, fontsize=8.0, bold=True)

    box(ax, 0.300, 0.070, 0.400, 0.080,
        "USERS: district control room · disaster-management authority · researcher",
        color="#0b2545", edge=NAVY, fontsize=8.2, bold=True, text_color="white")
    arrow(ax, (0.500, 0.215), (0.500, 0.155), color=GREEN, lw=1.8)

    for x in (0.129, 0.379, 0.629, 0.873):
        arrow(ax, (x, 0.855), (x, 0.787), color="#8fa3b5")
    for x in (0.129, 0.379, 0.629):
        arrow(ax, (x, 0.705), (x, 0.637), color="#8fa3b5")
    for x in (0.102, 0.295, 0.543, 0.770, 0.918):
        arrow(ax, (x, 0.550), (x, 0.479), color="#8fa3b5")
    arrow(ax, (0.867, 0.397), (0.867, 0.312), color=GREEN, lw=1.8)
    arrow(ax, (0.543, 0.397), (0.543, 0.312), color="#8fa3b5", ls="--")
    arrow(ax, (0.373, 0.397), (0.373, 0.312), color="#8fa3b5", ls="--")

    ax.text(0.012, 0.018,
            "Every arrow is implemented in code. data_generation.py substitutes for the real merge when no\n"
            "public dataset has been downloaded — and every simulated row is labelled synthetic end-to-end.",
            fontsize=7.2, color="#5d6d7e", style="italic")
    return save(fig, FIGURES_DIR / "19_system_architecture.png")


def data_flow() -> str:
    fig, ax = plt.subplots(figsize=(12.4, 6.8))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    ax.set_title("Data Flow Diagram — Level 1", fontsize=13, fontweight="bold", pad=10)

    box(ax, 0.015, 0.74, 0.145, 0.095, "Dataset\nproviders\n(IMD, NASA, ESA)",
        color="#fdecea", edge="#e6a49d", fontsize=7.4)
    box(ax, 0.015, 0.30, 0.145, 0.095, "District\nofficer\n(user)", color="#fdecea",
        edge="#e6a49d", fontsize=7.4)

    procs = [
        (0.215, 0.790, "P1\nAcquire &\nvalidate schema"),
        (0.215, 0.590, "P2\nClean\n(dupes, bounds)"),
        (0.215, 0.390, "P3\nFeature\nengineering"),
        (0.215, 0.190, "P4\nSplit · CV\nGridSearch"),
        (0.505, 0.590, "P5\nEvaluate\n(recall, AUC, FN)"),
        (0.505, 0.390, "P6\nChoose threshold\n& save model"),
        (0.505, 0.190, "P7\nPredict\n(batch / single)"),
        (0.795, 0.190, "P8\nDashboard\nrender"),
    ]
    for x, y, label in procs:
        box(ax, x, y, 0.165, 0.100, label, color="#e8eef6", edge=NAVY, fontsize=7.4)

    stores = [
        (0.395, 0.795, "D1 · data/raw\nflood_risk_raw.csv"),
        (0.395, 0.615, "D2 · data/processed\nflood_risk_clean.csv"),
        (0.700, 0.615, "D3 · models/metrics.json\ncomparison · FN · lead time"),
        (0.700, 0.415, "D4 · models/\nflood_risk_pipeline.joblib"),
        (0.795, 0.065, "D5 · reports/figures\ncharts for report & dashboard"),
    ]
    for x, y, label in stores:
        box(ax, x, y, 0.185, 0.072, label, color="#fff8e6", edge=AMBER, fontsize=7.0)

    arrow(ax, (0.160, 0.79), (0.213, 0.83), color=NAVY)
    arrow(ax, (0.297, 0.79), (0.393, 0.83), color=NAVY)
    arrow(ax, (0.395, 0.795), (0.299, 0.645), color=NAVY, rad=-0.15)
    arrow(ax, (0.297, 0.59), (0.393, 0.65), color=NAVY)
    arrow(ax, (0.487, 0.615), (0.505, 0.645), color=NAVY)
    arrow(ax, (0.297, 0.39), (0.393, 0.615), color=NAVY, rad=0.1)
    arrow(ax, (0.297, 0.24), (0.503, 0.615), color=NAVY, rad=-0.12, ls="--")
    arrow(ax, (0.588, 0.59), (0.698, 0.65), color=NAVY)
    arrow(ax, (0.505, 0.50), (0.505, 0.455), color=NAVY)
    arrow(ax, (0.588, 0.39), (0.698, 0.455), color=NAVY)
    arrow(ax, (0.580, 0.31), (0.698, 0.415), color=NAVY, rad=-0.2)
    arrow(ax, (0.588, 0.19), (0.793, 0.215), color=GREEN, lw=1.8)
    arrow(ax, (0.880, 0.19), (0.880, 0.140), color=GREEN)
    arrow(ax, (0.795, 0.30), (0.162, 0.345), color=GREEN, rad=0.14, lw=1.8)
    ax.text(0.40, 0.245, "probability + binary + risk band", fontsize=7.2,
            color=GREEN, style="italic")
    ax.text(0.29, 0.868, "daily grids + event catalogue", fontsize=7.0, color=NAVY,
            style="italic")

    ax.text(0.015, 0.025,
            "Level 0 view: providers → system → user.   P1–P3 are batch (offline);  P7–P8 run per request.",
            fontsize=7.4, color="#5d6d7e", style="italic")
    return save(fig, FIGURES_DIR / "20_data_flow_diagram.png")


# --------------------------------------------------------------------------- #
# Slide deck
# --------------------------------------------------------------------------- #
def build_deck() -> str | None:
    try:
        from pptx import Presentation
        from pptx.dml.color import RGBColor
        from pptx.util import Inches, Pt
    except Exception as exc:                     # pragma: no cover
        print(f"[deck] python-pptx unavailable: {exc}")
        return None

    metrics = json.loads(METRICS_PATH.read_text()) if METRICS_PATH.exists() else None
    out_dir = REPORTS_DIR / "presentation"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "Flash_Flood_Risk_Presentation.pptx"

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    def rgb(hexstr: str):
        return RGBColor.from_string(hexstr.lstrip("#").upper())

    def slide(title: str, subtitle: str | None = None):
        s = prs.slides.add_slide(blank)
        bar = s.shapes.add_shape(1, 0, 0, prs.slide_width, Inches(1.15))
        bar.fill.solid(); bar.fill.fore_color.rgb = rgb(NAVY)
        bar.line.fill.background()
        tb = s.shapes.add_textbox(Inches(0.55), Inches(0.24), Inches(12.2), Inches(0.7))
        p = tb.text_frame.paragraphs[0]
        p.text = title
        p.font.size = Pt(26); p.font.bold = True; p.font.color.rgb = rgb("#ffffff")
        if subtitle:
            sb = s.shapes.add_textbox(Inches(0.58), Inches(1.28), Inches(12.2), Inches(0.5))
            sp = sb.text_frame.paragraphs[0]
            sp.text = subtitle
            sp.font.size = Pt(13); sp.font.color.rgb = rgb("#5d6d7e"); sp.font.italic = True
        return s

    def bullets(s, items, left=0.65, top=1.85, width=6.6, size=15):
        tb = s.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(5))
        tf = tb.text_frame; tf.word_wrap = True
        for i, item in enumerate(items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            level, text = 0, item
            if item.startswith("  - "):
                level, text = 1, item[4:]
            p.text = ("• " if level == 0 else "– ") + text
            p.level = level
            p.font.size = Pt(size if level == 0 else size - 2)
            p.font.color.rgb = rgb(TEXT)
            p.space_after = Pt(7)
        return tb

    def picture(s, name, left=7.2, top=1.9, width=5.6) -> bool:
        path = FIGURES_DIR / name
        if path.exists():
            s.shapes.add_picture(str(path), Inches(left), Inches(top), width=Inches(width))
            return True
        return False

    def table(s, rows, left=0.65, top=1.95, width=8.2, height=3.6, font=10):
        shape = s.shapes.add_table(len(rows), len(rows[0]), Inches(left), Inches(top),
                                   Inches(width), Inches(height))
        tbl = shape.table
        for r, row in enumerate(rows):
            for c, val in enumerate(row):
                cell = tbl.cell(r, c)
                cell.text = str(val)
                for p in cell.text_frame.paragraphs:
                    p.font.size = Pt(font)
                    p.font.bold = (r == 0)
                    p.font.color.rgb = rgb("#ffffff" if r == 0 else TEXT)
                cell.fill.solid()
                cell.fill.fore_color.rgb = rgb(NAVY if r == 0
                                               else ("#f4f7fa" if r % 2 else "#ffffff"))
        return tbl

    # ---------------- 1 · title ----------------
    s = prs.slides.add_slide(blank)
    bg = s.shapes.add_shape(1, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid(); bg.fill.fore_color.rgb = rgb(NAVY); bg.line.fill.background()
    acc = s.shapes.add_shape(1, Inches(0.9), Inches(2.05), Inches(1.5), Inches(0.09))
    acc.fill.solid(); acc.fill.fore_color.rgb = rgb("#2ec4b6"); acc.line.fill.background()

    tb = s.shapes.add_textbox(Inches(0.9), Inches(1.05), Inches(11.6), Inches(0.6))
    p = tb.text_frame.paragraphs[0]
    p.text = "SMART INDIA HACKATHON 2026  ·  SIH26192"
    p.font.size = Pt(13); p.font.bold = True; p.font.color.rgb = rgb("#7fd1c8")

    tb = s.shapes.add_textbox(Inches(0.9), Inches(2.30), Inches(11.6), Inches(2))
    tf = tb.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = "Flash-Flood Risk Prediction for Hilly Terrain"
    p.font.size = Pt(40); p.font.bold = True; p.font.color.rgb = rgb("#ffffff")
    p2 = tf.add_paragraph()
    p2.text = "Using supervised machine learning with terrain-feature integration"
    p2.font.size = Pt(19); p2.font.color.rgb = rgb("#c9d6e3")

    tb = s.shapes.add_textbox(Inches(0.9), Inches(5.25), Inches(11.6), Inches(1.5))
    tf = tb.text_frame
    for i, line in enumerate([
        "Binary classifier · rainfall + soil + terrain → flood / no flood",
        "Recall-first evaluation · lead-time analysis · location-wise risk",
        "B.Tech Computer Science — Artificial Intelligence & Machine Learning",
    ]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.font.size = Pt(13); p.font.color.rgb = rgb("#9fb3c8")

    # ---------------- 2 · problem ----------------
    s = slide("The problem", "Why hilly terrain needs minutes, not hours")
    bullets(s, [
        "Flash floods are among the deadliest hydro-meteorological hazards in the "
        "Himalaya and the Western Ghats.",
        "Steep slopes + shallow soil concentrate water within minutes; daily rainfall "
        "warnings arrive too late.",
        "Operational tools (HEC-HMS, MIKE) need calibrated hydrological models and "
        "dense gauge networks that hilly districts lack.",
        "Gap: a data-driven, location-aware, probability-based warning that runs on "
        "free satellite and reanalysis data.",
        "Objective: predict P(flash flood) for a (location, issue time, lead-time) triple.",
    ], width=7.0, size=15)
    picture(s, "07_location_risk.png", left=7.6, top=2.1, width=5.2)

    # ---------------- 3 · objectives ----------------
    s = slide("Objectives & scope", "What the system does — and what it deliberately does not")
    bullets(s, [
        "Binary output at a recall-tuned threshold; probability exposed for decisions.",
        "Integrate 12 environmental/terrain parameters, incl. slope, river proximity, "
        "drainage density.",
        "Compare 7 supervised learners with identical preprocessing and CV protocol.",
        "Quantify the cost of errors: false-negative analysis, per-location performance, "
        "lead-time curves.",
        "Deliver a Streamlit dashboard plus reproducible artefacts (model, metrics, figures).",
        "  - Not a hydrodynamic flood-routing model.",
        "  - Not yet a live operational system (no telemetry ingestion).",
    ], width=7.0, size=15)
    picture(s, "06_land_cover.png", left=7.8, top=2.2, width=5.0)

    if metrics:
        best = metrics["best_model"]
        tb = metrics["test"][best]

        # ---------------- 4 · data ----------------
        s = slide("Dataset & provenance", "Honest labelling of what the model learned from")
        bullets(s, [
            f"Development set: {metrics['dataset']['rows_total']:,} rows × "
            f"{metrics['dataset']['n_features_modelled']} modelled features, "
            f"{metrics['dataset']['locations']} hilly stations.",
            f"Positive rate {metrics['dataset']['positive_rate']:.1%} — realistic imbalance.",
            "SIMULATED by a physics-informed generator: hazard = runoff × saturation × "
            "runoff-coefficient × terrain × proximity × window.",
            "Every row carries is_synthetic = 1 and a data_source stamp; never presented "
            "as an observation.",
            "Real build path: IMD + GPM IMERG, C3S soil moisture, SRTM slope, HydroSHEDS "
            "rivers, ESA WorldCover, DFO/GFD labels.",
            "Merge documented in docs/PROVENANCE.md and data/reference/merge_recipe.txt.",
        ], width=7.0, size=13.5)
        picture(s, "01_missing_values.png", left=7.7, top=2.0, width=5.2)

        # ---------------- 5 · features ----------------
        s = slide("Features and why they matter", "Physics first, ML second")
        rows = [["Feature", "Role in flash flooding"],
                ["Rainfall intensity", "Exceeds infiltration capacity"],
                ["Cumulative rainfall", "Volume available for runoff"],
                ["7-day antecedent rain", "Catchment priming"],
                ["Soil moisture", "Saturation → runoff coefficient ↑"],
                ["Slope", "Shortens time of concentration"],
                ["River proximity", "Floodplain exposure"],
                ["Drainage density", "Speed of channel concentration"],
                ["Land cover", "Runoff coefficient (forest 0.3 → urban 0.85)"],
                ["Prediction window", "Lead time being forecast"]]
        table(s, rows, left=0.65, top=1.9, width=6.6, height=4.4, font=11)
        bullets(s, [
            "+ 7 engineered features: runoff index, saturation pressure, concentration "
            "time, flashiness, antecedent wetness, month sin/cos.",
            "Terrain acts as a multiplier: steep slope and a nearby river only matter "
            "when the rain is heavy.",
            "Engineered features live inside the pipeline, so training and inference "
            "cannot drift apart.",
        ], left=7.7, top=2.1, width=5.0, size=13)

        # ---------------- 6 · method ----------------
        s = slide("Methodology", "Leakage-free and reproducible")
        bullets(s, [
            "Clean: dedupe, physical bounds, alias mapping, typed columns.",
            "Impute + scale + one-hot INSIDE the Pipeline (train-fold statistics only).",
            "80/20 stratified hold-out; 5-fold StratifiedKFold on the training half.",
            "GridSearchCV (refit on ROC-AUC) inside each fold — test set never seen.",
            "Threshold by maximising F₂ on out-of-fold predictions.",
            "Selection: 0.40·recall + 0.25·F1 + 0.25·AUC + 0.10·precision.",
            "random_state = 42 everywhere → identical results on re-run.",
        ], width=7.2, size=13.5)
        picture(s, "19_system_architecture.png", left=7.5, top=1.85, width=5.5)

        # ---------------- 7 · EDA ----------------
        s = slide("What the data says", "EDA before any modelling")
        bullets(s, [
            "Strongest signals: rainfall intensity, cumulative rain, 7-day history, "
            "soil moisture — the physically expected order.",
            "Flood rate rises with the prediction window (12.7 % at 1 h → 24.1 % at 24 h).",
            "Land cover orders risk as hydrology predicts: urban > barren > agriculture "
            "> grassland > forest.",
            "Missing values 1–3.5 % in six columns: imputed, not dropped.",
            "No feature correlates near 1.0 with the label → no leakage detected.",
        ], width=6.4, size=13.5)
        picture(s, "08_rainfall_vs_soilmoisture.png", left=7.3, top=1.9, width=5.6)

        # ---------------- 8 · results ----------------
        s = slide("Model comparison", "Held-out test set · 7 algorithms · identical protocol")
        rows = [["Model", "Recall", "Precision", "F1", "ROC-AUC", "FN rate"]]
        for r in metrics["comparison"]:
            rows.append([r["model"], f"{r['recall']:.3f}", f"{r['precision']:.3f}",
                         f"{r['f1']:.3f}", f"{r['roc_auc']:.3f}",
                         f"{r['false_negative_rate']:.3f}"])
        table(s, rows, left=0.65, top=1.85, width=7.6, height=4.3, font=10)
        bullets(s, [
            f"Winner: {best}",
            f"Recall {tb['recall']:.3f} at threshold {metrics['decision_threshold']:.2f}",
            f"ROC-AUC {tb['roc_auc']:.3f} · PR-AUC {tb['pr_auc']:.3f}",
            f"Missed floods: {tb['fn']} of {tb['positives']}",
            "Logistic Regression stays competitive — always report the interpretable "
            "baseline.",
        ], left=8.6, top=2.0, width=4.4, size=13)

        # ---------------- 9 · curves ----------------
        s = slide("ROC, PR and the confusion matrix", "Accuracy is not the metric that matters")
        picture(s, "11_roc_curves.png", left=0.55, top=1.85, width=4.0)
        picture(s, "12_pr_curves.png", left=4.70, top=1.85, width=4.0)
        picture(s, "10_confusion_matrix.png", left=8.90, top=1.85, width=3.9)

        # ---------------- 10 · errors ----------------
        s = slide("Error analysis", "Where the system fails, and why it matters")
        fn_rows = [["Group", "Count", "Mean cum. rain (mm)", "Mean soil moisture (%)"]]
        for row in metrics["false_negative"]["profile"]:
            if row["metric"] in ("count", "cumulative_rainfall_mm", "soil_moisture_pct"):
                fn_rows.append([row["metric"], row["missed_floods_FN"],
                                row["caught_floods_TP"], row["false_alarms_FP"]])
        table(s, fn_rows, left=0.65, top=1.9, width=6.6, height=1.6, font=10)
        bullets(s, [
            f"False negatives: {metrics['false_negative']['count']} "
            f"(rate {metrics['false_negative']['rate']:.3f}).",
            "Missed floods cluster at lower rainfall and lower soil moisture: the model "
            "is cautious in the mid-range.",
            "Fix by lowering the threshold (accept more false alarms) or by adding "
            "features that describe the missed regime.",
            "Never fix it by tuning on the test set.",
        ], left=0.65, top=3.75, width=6.9, size=12.5)
        picture(s, "15_lead_time.png", left=7.6, top=2.2, width=5.2)

        # ---------------- 11 · explainability ----------------
        s = slide("Explainability", "Three methods, one conclusion")
        if not picture(s, "18_shap_summary.png", left=0.6, top=1.85, width=5.9):
            picture(s, "16_feature_importance.png", left=0.6, top=1.85, width=5.9)
        bullets(s, [
            "Rainfall and antecedent moisture dominate — matches physical expectation.",
            "Terrain features are secondary but essential as multipliers: they decide how "
            "much of that rain becomes a flood.",
            "Tree importance > permutation importance ⇒ features are partly "
            "interchangeable (intensity vs cumulative rain).",
            "SHAP confirms direction: wet soil + heavy rain always push risk up.",
        ], left=7.0, top=1.95, width=5.9, size=12.5)

        # ---------------- 12 · contribution ----------------
        s = slide("What is novel here", "Beyond a standard classification exercise")
        bullets(s, [
            "Recall-first decision policy: the threshold is optimised on out-of-fold data, "
            "and the precision it costs is reported explicitly.",
            "Lead-time-aware evaluation: skill per window (1/3/6/12/24 h), not one number.",
            "False-negative forensics: profile, per-location breakdown, worst cases — the "
            "errors a disaster manager actually cares about.",
            "Terrain treated as an interaction, not just another column (concentration "
            "time, flashiness, runoff index).",
            "Provenance discipline: simulated rows can never be mistaken for observations.",
        ], width=11.4, size=17)

        # ---------------- 13 · limitations ----------------
        s = slide("Limitations", "What a reviewer should challenge us on")
        bullets(s, [
            "Headline metrics come from a SIMULATED dataset; real skill is unproven until "
            "the public-data merge is completed.",
            "14 stations, not a fine grid — spatial resolution limits transferability.",
            "Static terrain cannot explain event-to-event variation by itself.",
            "No hydrological routing: upstream water movement is not simulated.",
            "Event catalogues carry reporting bias towards populated, well-documented areas.",
            "Risk bands (Low/Moderate/High) are a UI convention, not a trained class.",
        ], width=11.4, size=17)

        # ---------------- 14 · roadmap ----------------
        s = slide("Next steps", "From proof of concept to a usable warning service")
        bullets(s, [
            "Phase 1 — merge the real datasets and retrain; no code change, only the CSV.",
            "Phase 2 — spatio-temporal validation: split by catchment and by year, add "
            "spatial cross-validation.",
            "Phase 3 — sequence models (LSTM) or survival models over rainfall time series.",
            "Phase 4 — probability calibration (isotonic / Platt) so “70 %” really means "
            "7 in 10.",
            "Phase 5 — integrate IMD nowcasts and SMS/IVR alerts for district control rooms.",
        ], width=11.4, size=16)

    # ---------------- closing ----------------
    s = prs.slides.add_slide(blank)
    bg = s.shapes.add_shape(1, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid(); bg.fill.fore_color.rgb = rgb(NAVY); bg.line.fill.background()
    tb = s.shapes.add_textbox(Inches(1.0), Inches(2.4), Inches(11.3), Inches(2))
    tf = tb.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = "Thank you"
    p.font.size = Pt(44); p.font.bold = True; p.font.color.rgb = rgb("#ffffff")
    p2 = tf.add_paragraph()
    p2.text = "Questions — the viva answers are in docs/VIVA_QA.md"
    p2.font.size = Pt(18); p2.font.color.rgb = rgb("#9fb3c8")
    p3 = tf.add_paragraph()
    p3.text = ("Reproduce: build_dataset → run_eda → run_training → "
               "streamlit run app/streamlit_app.py")
    p3.font.size = Pt(12); p3.font.color.rgb = rgb("#7f97ad")

    prs.save(out_path)
    print(f"[deck] wrote {out_path}  ({len(prs.slides._sldIdLst)} slides)")
    return str(out_path)


def main() -> None:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    print("[diagram]", architecture())
    print("[diagram]", data_flow())
    deck = build_deck()
    if deck:
        print("[deck]", deck)


if __name__ == "__main__":
    main()

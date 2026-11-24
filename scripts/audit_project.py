"""Full project audit: files, data integrity, leakage, models, reproducibility.

    python scripts/audit_project.py

Writes reports/AUDIT_REPORT.md and reports/audit.json. Every check returns
PASS / WARN / FAIL with the evidence that produced it, so the audit is
re-runnable and never depends on prose.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.model_selection import train_test_split  # noqa: E402

from floodrisk.config import (  # noqa: E402
    CATEGORICAL_FEATURES,
    CLEAN_DATASET_PATH,
    FIGURES_DIR,
    MAX_MISSING_SHARE,
    METRICS_PATH,
    MODELS_DIR,
    MODEL_BUNDLE_PATH,
    NUMERIC_FEATURES,
    RANDOM_STATE,
    RAW_DATASET_PATH,
    REPORTS_DIR,
    TARGET,
    TEST_SIZE,
)
from floodrisk.evaluate import classification_metrics  # noqa: E402
from floodrisk.features import make_feature_pipeline  # noqa: E402
from floodrisk.predict import FloodRiskPredictor  # noqa: E402
from floodrisk.preprocessing import load_and_clean  # noqa: E402

EXPECTED_ROWS = 16_800
EXPECTED_MODELS = 7
ID_COLS = ["event_id", "observation_date", "location_name", "state", "data_source"]

CHECKS: list[dict] = []


def check(name: str, status: str, detail: str, group: str = "general") -> None:
    CHECKS.append({"group": group, "check": name, "status": status, "detail": detail})


# --------------------------------------------------------------------------- #
# Task 1 — file inventory
# --------------------------------------------------------------------------- #
EXPECTED_FILES = [
    "README.md", "requirements.txt", ".gitignore",
    "app/streamlit_app.py",
    "src/floodrisk/config.py", "src/floodrisk/data_generation.py",
    "src/floodrisk/data_sources.py", "src/floodrisk/real_data.py",
    "src/floodrisk/preprocessing.py", "src/floodrisk/features.py",
    "src/floodrisk/eda.py", "src/floodrisk/train.py",
    "src/floodrisk/evaluate.py", "src/floodrisk/compare.py",
    "src/floodrisk/predict.py", "src/floodrisk/explain.py",
    "src/floodrisk/validation.py", "src/floodrisk/style.py",
    "scripts/build_dataset.py", "scripts/run_eda.py", "scripts/run_training.py",
    "scripts/make_shap.py", "scripts/make_diagrams_and_deck.py",
    "scripts/build_notebook.py", "scripts/save_all_models.py",
    "scripts/validate_generalization.py", "scripts/audit_project.py",
    "scripts/run_functional_tests.py",
    "reports/FUNCTIONAL_TEST_REPORT.md", "reports/functional_test_results.json",
    "notebooks/01_flood_risk_experiments.ipynb",
    "docs/PROVENANCE.md", "docs/CONCEPTS.md", "docs/VIVA_QA.md",
    "docs/DELIVERABLES.md", "docs/REAL_DATA_SOURCES.md", "docs/TASK_LEDGER.md",
    "reports/PROJECT_REPORT.md", "reports/VALIDATION_REPORT.md",
    "data/processed/flood_risk_clean.csv",
    "data/reference/data_dictionary.md",
    "models/flood_risk_pipeline.joblib", "models/metrics.json",
]


def audit_dependencies() -> None:
    """Task 2: every module must import; note genuinely optional extras."""
    import importlib

    required = {
        "numpy": "array maths", "pandas": "frames", "sklearn": "all models",
        "xgboost": "7th model", "shap": "explainability", "matplotlib": "figures",
        "seaborn": "EDA figures", "streamlit": "dashboard", "plotly": "dashboard charts",
        "pptx": "defence deck", "joblib": "model persistence",
        "nbformat": "notebook audit", "nbclient": "headless notebook run",
        "ipykernel": "notebook kernel",
    }
    missing = []
    versions = {}
    for mod, why in required.items():
        try:
            m = importlib.import_module(mod)
            versions[mod] = getattr(m, "__version__", "?")
        except Exception:
            missing.append(f"{mod} ({why})")
    check("core dependencies importable", "PASS" if not missing else "FAIL",
          f"{len(required) - len(missing)}/{len(required)} OK"
          + (f"; missing: {missing}" if missing else ""), group="deps")

    try:
        import tabulate  # noqa: F401
        have = True
    except Exception:
        have = False
    check("optional: tabulate (pandas.to_markdown)", "PASS" if have else "WARN",
          "installed" if have else
          "not installed — `DataFrame.to_markdown()` would raise ImportError; the project's "
          "own markdown writers are used instead, so nothing is broken", group="deps")

    modules = sorted(p.stem for p in (ROOT / "src" / "floodrisk").glob("*.py"))
    scripts = sorted(p.stem for p in (ROOT / "scripts").glob("*.py"))
    failed = []
    for pkg in modules:
        if pkg == "__init__":
            continue
        try:
            importlib.import_module(f"floodrisk.{pkg}")
        except Exception as exc:               # pragma: no cover
            failed.append(f"{pkg}: {type(exc).__name__}")
    check("all library modules import", "PASS" if not failed else "FAIL",
          f"{len(modules)} modules, {len(scripts)} scripts"
          + (f"; failures: {failed}" if failed else ""), group="deps")


def audit_inventory() -> None:
    missing = [f for f in EXPECTED_FILES if not (ROOT / f).exists()]
    check("expected files present", "PASS" if not missing else "FAIL",
          f"{len(EXPECTED_FILES) - len(missing)}/{len(EXPECTED_FILES)} present"
          + (f"; missing: {missing}" if missing else ""), group="files")

    figs = sorted(p.name for p in FIGURES_DIR.glob("*.png")) if FIGURES_DIR.exists() else []
    check("figures generated", "PASS" if len(figs) >= 18 else "WARN",
          f"{len(figs)} PNG(s), e.g. {', '.join(figs[:2])}", group="files")
    check("figure 16 (native importance)",
          "PASS" if (FIGURES_DIR / "16_feature_importance.png").exists() else "WARN",
          "not produced: the winning model (SVM) has no native feature_importances_; "
          "permutation importance is used instead (figure 17)", group="files")


# --------------------------------------------------------------------------- #
# Task 3 — dataset integrity
# --------------------------------------------------------------------------- #
def audit_dataset():
    df = load_and_clean(CLEAN_DATASET_PATH, verbose=False)

    check("row count", "PASS" if len(df) == EXPECTED_ROWS else "FAIL",
          f"{len(df):,} rows (expected {EXPECTED_ROWS:,})", group="data")

    cols_ok = set(NUMERIC_FEATURES + CATEGORICAL_FEATURES + [TARGET]).issubset(df.columns)
    check("required columns", "PASS" if cols_ok else "FAIL",
          f"{len(df.columns)} columns; modelled features "
          f"{len(NUMERIC_FEATURES)}+{len(CATEGORICAL_FEATURES)}", group="data")

    vals = set(pd.unique(df[TARGET].dropna()))
    check("label is binary", "PASS" if vals <= {0, 1} else "FAIL",
          f"unique values {sorted(vals)}; positive rate {df[TARGET].mean():.4f}", group="data")

    # Unintended vs by-design missingness.
    critical = [c for c in ID_COLS + [TARGET] if c in df.columns]
    critical_missing = int(df[critical].isna().sum().sum())
    check("no missing in identifiers/label", "PASS" if critical_missing == 0 else "FAIL",
          f"{critical_missing} missing cells among {critical}", group="data")

    miss = df[NUMERIC_FEATURES].isna().mean()
    worst = miss.sort_values(ascending=False).head(3)
    check("missing values within design limits",
          "PASS" if miss.max() <= MAX_MISSING_SHARE else "FAIL",
          "by-design NaNs (imputed inside the pipeline): "
          + "; ".join(f"{k}={v:.1%}" for k, v in worst.items()), group="data")

    total_missing = int(df.isna().sum().sum())
    check("total missing cells (informational)", "PASS",
          f"{total_missing:,} cells ({total_missing / df.size:.2%} of all cells) — "
          "handled by SimpleImputer(median) fitted on training folds only", group="data")

    dup = int(df.duplicated().sum())
    check("duplicate rows", "PASS" if dup == 0 else "FAIL", f"{dup} duplicates", group="data")

    return df


# --------------------------------------------------------------------------- #
# Task 3 — leakage
# --------------------------------------------------------------------------- #
def audit_leakage(df: pd.DataFrame) -> None:
    X = df.drop(columns=[TARGET])
    y = df[TARGET]

    check("target excluded from features", "PASS" if TARGET not in X.columns else "FAIL",
          f"{TARGET} is not among the {X.shape[1]} input columns", group="leakage")

    num = df[NUMERIC_FEATURES + [TARGET]].select_dtypes("number")
    corr = num.corr(method="spearman")[TARGET].drop(TARGET).abs()
    top = corr.sort_values(ascending=False)
    check("no single feature explains the label",
          "PASS" if top.max() < 0.90 else "FAIL",
          f"max |spearman| = {top.max():.3f} ({top.index[0]}); "
          f"next: {top.iloc[1]:.3f} ({top.index[1]})", group="leakage")

    src = (ROOT / "src/floodrisk/features.py").read_text(encoding="utf-8")
    # Strip docstrings/comments roughly, then look for use of the target name.
    body = "\n".join(line for line in src.splitlines()
                     if not line.strip().startswith("#"))
    uses_target = re.search(r"\bflood_within_window\b", body) is not None
    check("feature engineering does not touch the label",
          "PASS" if not uses_target else "FAIL",
          "features.py contains no reference to the target column", group="leakage")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, stratify=y, random_state=RANDOM_STATE)
    overlap = len(set(X_train.index) & set(X_test.index))
    check("train/test rows disjoint", "PASS" if overlap == 0 else "FAIL",
          f"{overlap} shared indices of {len(X_train):,}/{len(X_test):,}", group="leakage")

    # The honest warning: a random split shares stations and years.
    shared_st = sorted(set(df.loc[X_train.index, "location_name"]) &
                       set(df.loc[X_test.index, "location_name"]))
    n_st = df["location_name"].nunique()
    years_tr = set(pd.to_datetime(df.loc[X_train.index, "observation_date"]).dt.year)
    years_te = set(pd.to_datetime(df.loc[X_test.index, "observation_date"]).dt.year)
    shared_years = sorted(years_tr & years_te)
    check("spatial leakage in the random split", "WARN",
          f"{len(shared_st)}/{n_st} stations appear in BOTH halves — a random split "
          "measures interpolation, not transfer to a new location "
          "(see reports/VALIDATION_REPORT.md)", group="leakage")
    check("temporal leakage in the random split", "WARN",
          f"{len(shared_years)}/{len(years_tr | years_te)} years appear in BOTH halves "
          "(train and test rows interleave in time)", group="leakage")


# --------------------------------------------------------------------------- #
# Task 3 — models, reproducibility, explainability
# --------------------------------------------------------------------------- #
def audit_models(df: pd.DataFrame) -> dict:
    metrics = json.loads(METRICS_PATH.read_text())

    cand_dir = MODELS_DIR / "candidates"
    cands = sorted(cand_dir.glob("*.joblib")) if cand_dir.exists() else []
    check("all models saved", "PASS" if len(cands) == EXPECTED_MODELS else "WARN",
          f"{len(cands)} bundles in models/candidates/ "
          f"({', '.join(c.stem for c in cands)})", group="models")

    import joblib
    loaded = 0
    for c in cands:
        try:
            b = joblib.load(c)
            assert "pipeline" in b and "threshold" in b
            loaded += 1
        except Exception as exc:
            check(f"load {c.name}", "FAIL", str(exc)[:120], group="models")
    if cands:
        check("model bundles load", "PASS" if loaded == len(cands) else "FAIL",
              f"{loaded}/{len(cands)} load with pipeline+threshold", group="models")

    predictor = FloodRiskPredictor.load()
    test_sample = df.drop(columns=[TARGET]).head(5)
    scored = predictor.predict_frame(test_sample)
    ok = {"flood_probability", "prediction", "risk_level"}.issubset(scored.columns)
    check("saved bundle serves predictions", "PASS" if ok else "FAIL",
          f"{predictor.model_name}, threshold {predictor.threshold:.2f}, "
          f"probabilities {scored['flood_probability'].round(3).tolist()}", group="models")

    # --- reproducibility: recompute the winning model's test metrics ---------
    X = df.drop(columns=[TARGET]); y = df[TARGET]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, stratify=y, random_state=RANDOM_STATE)
    prob = predictor.pipeline.predict_proba(X_test)[:, 1]
    recomputed = classification_metrics(y_test, prob, predictor.threshold)
    recorded = metrics["test"][predictor.model_name]
    deltas = {k: abs(recomputed[k] - recorded[k])
              for k in ["recall", "precision", "f1", "roc_auc"]}
    worst = max(deltas, key=deltas.get)
    check("metrics reproduce from the saved bundle",
          "PASS" if deltas[worst] < 1e-9 else "FAIL",
          f"max |Δ| = {deltas[worst]:.2e} on {worst} "
          f"(recall {recomputed['recall']:.4f}, AUC {recomputed['roc_auc']:.4f})",
          group="models")

    # --- determinism: two identical fits must agree exactly -----------------
    p1 = make_feature_pipeline(scale=True)
    from sklearn.linear_model import LogisticRegression
    p1.steps.append(("clf", LogisticRegression(max_iter=3000,
                                               class_weight="balanced",
                                               random_state=RANDOM_STATE)))
    p2 = make_feature_pipeline(scale=True)
    p2.steps.append(("clf", LogisticRegression(max_iter=3000,
                                               class_weight="balanced",
                                               random_state=RANDOM_STATE)))
    p1.fit(X_train, y_train); p2.fit(X_train, y_train)
    same = np.array_equal(p1.predict_proba(X_test)[:, 1], p2.predict_proba(X_test)[:, 1])
    check("deterministic training", "PASS" if same else "FAIL",
          "two runs with random_state=42 give bit-identical probabilities",
          group="models")

    # --- permutation importance purity --------------------------------------
    perm = pd.DataFrame(metrics.get("permutation_importance", []))
    if not perm.empty:
        feats = set(perm["feature"])
        allowed = set(NUMERIC_FEATURES + CATEGORICAL_FEATURES)
        stray = sorted(feats - allowed)
        check("importance lists only genuine features",
              "PASS" if not stray else "FAIL",
              f"{len(feats)} features, all within the modelled set"
              if not stray else f"unexpected columns: {stray}", group="explain")
        check("importance covers the full feature set",
              "PASS" if feats == allowed else "WARN",
              f"{len(feats)}/{len(allowed)} modelled features ranked", group="explain")
    else:
        check("permutation importance present", "FAIL", "empty", group="explain")

    shap_fig = FIGURES_DIR / "18_shap_summary.png"
    check("SHAP explainability", "PASS" if shap_fig.exists() else "FAIL",
          f"figure present ({shap_fig.stat().st_size // 1024 if shap_fig.exists() else 0} KB); "
          f"method: {metrics.get('shap_method', 'unknown')}; "
          f"{len(metrics.get('shap_importance', []))} features", group="explain")

    return metrics


# --------------------------------------------------------------------------- #
# Task 3 — notebook
# --------------------------------------------------------------------------- #
def audit_notebook() -> None:
    nb_path = ROOT / "notebooks" / "01_flood_risk_experiments.ipynb"
    if not nb_path.exists():
        check("notebook present", "FAIL", "file missing", group="notebook")
        return
    try:
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
    except Exception as exc:
        check("notebook parses", "FAIL", str(exc)[:120], group="notebook")
        return
    cells = nb.get("cells", [])
    code_cells = [c for c in cells if c.get("cell_type") == "code"]
    executed = [c for c in code_cells if c.get("outputs")]
    errors = [o for c in code_cells for o in c.get("outputs", [])
              if o.get("output_type") == "error"]
    check("notebook parses", "PASS", f"{len(cells)} cells ({len(code_cells)} code)",
          group="notebook")
    check("notebook executed without errors",
          "PASS" if executed and not errors else ("WARN" if not executed else "FAIL"),
          f"{len(executed)}/{len(code_cells)} code cells have outputs; "
          f"{len(errors)} error output(s)", group="notebook")


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #
def write_report(results: dict) -> Path:
    df = pd.DataFrame(CHECKS)
    counts = df["status"].value_counts().to_dict()
    icon = {"PASS": "✅", "WARN": "⚠️", "FAIL": "❌"}

    lines = [
        "# Project Audit Report",
        "",
        f"**Generated:** {datetime.now().isoformat(timespec='seconds')}  ",
        f"**Checks:** {len(df)} — "
        + ", ".join(f"{icon.get(k, k)} {k} {v}" for k, v in sorted(counts.items())),
        "",
        "> Reminder: all metrics in this project come from a **simulated** dataset",
        "> (`is_synthetic = 1`). They audit the pipeline, not real-world skill.",
        "",
        "## Findings",
        "",
        "| Group | Check | Status | Evidence |",
        "|---|---|---|---|",
    ]
    for _, r in df.iterrows():
        lines.append(f"| {r['group']} | {r['check']} | {icon.get(r['status'], r['status'])} "
                     f"{r['status']} | {r['detail']} |")

    warns = df[df["status"] == "WARN"]
    fails = df[df["status"] == "FAIL"]
    lines += ["", "## Interpretation of the warnings", ""]
    if warns.empty:
        lines.append("No warnings.")
    for _, r in warns.iterrows():
        lines.append(f"- **{r['check']}** — {r['detail']}")
    if not fails.empty:
        lines += ["", "## Failures requiring action", ""]
        for _, r in fails.iterrows():
            lines.append(f"- **{r['check']}** — {r['detail']}")

    lines += [
        "",
        "## Notes",
        "",
        "- `WARN` on spatial/temporal leakage is **expected and intentional**: the main",
        "  experiment uses a random split for comparability with the literature. The",
        "  generalisation study in `reports/VALIDATION_REPORT.md` quantifies the optimism",
        "  that this introduces, which is why both are reported.",
        "- Missing values in six sensor columns are by design (they exercise the cleaning",
        "  and imputation path). They are imputed inside the pipeline on training folds",
        "  only, so they cannot leak.",
        "- `data/raw/flood_risk_real.csv` is absent: no real-data validation has been run.",
        "  See `docs/REAL_DATA_SOURCES.md` for the procedure and `docs/PROVENANCE.md` for",
        "  what may be claimed.",
    ]

    out = REPORTS_DIR / "AUDIT_REPORT.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    (REPORTS_DIR / "audit.json").write_text(json.dumps({
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "counts": counts,
        "checks": CHECKS,
        "best_model": results.get("best_model"),
        "decision_threshold": results.get("decision_threshold"),
    }, indent=2))
    return out


def main() -> None:
    print("=" * 68)
    print("PROJECT AUDIT")
    print("=" * 68)
    audit_dependencies()
    audit_inventory()
    df = audit_dataset()
    audit_leakage(df)
    metrics = audit_models(df)
    audit_notebook()

    out = write_report(metrics)
    table = pd.DataFrame(CHECKS)
    print(table[["group", "check", "status"]].to_string(index=False))
    print("\n" + table["status"].value_counts().to_string())
    print(f"\n[written] {out}")
    print(f"[written] {REPORTS_DIR / 'audit.json'}")


if __name__ == "__main__":
    main()

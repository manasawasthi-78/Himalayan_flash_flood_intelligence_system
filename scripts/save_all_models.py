"""Persist every compared algorithm, not just the winner.

The main training run stores only the winning bundle. This script refits all seven
models with the hyper-parameters recorded in ``models/metrics.json`` (so no grid
search is repeated), verifies each one loads and predicts, and writes them to
``models/candidates/``.

    python scripts/save_all_models.py

Refitting from recorded parameters also acts as a reproducibility check: the
resulting test metrics must match the ones in metrics.json.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import joblib  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.model_selection import train_test_split  # noqa: E402

from floodrisk.config import (  # noqa: E402
    CLEAN_DATASET_PATH,
    METRICS_PATH,
    MODELS_DIR,
    RANDOM_STATE,
    TARGET,
    TEST_SIZE,
)
from floodrisk.evaluate import classification_metrics  # noqa: E402
from floodrisk.features import make_feature_pipeline  # noqa: E402
from floodrisk.preprocessing import load_and_clean  # noqa: E402
from floodrisk.train import model_specs  # noqa: E402


def slug(name: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in name.lower()).strip("_")


def main() -> None:
    if not METRICS_PATH.exists():
        raise SystemExit("Run scripts/run_training.py first.")
    metrics = json.loads(METRICS_PATH.read_text())

    df = load_and_clean(CLEAN_DATASET_PATH, verbose=False)
    X = df.drop(columns=[TARGET])
    y = df[TARGET].astype(int)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, stratify=y, random_state=RANDOM_STATE)

    out_dir = MODELS_DIR / "candidates"
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    for name, (estimator, _grid, needs_scale, _why) in model_specs().items():
        params = metrics["cv"].get(name, {}).get("best_params", {})
        # GridSearchCV recorded pipeline-prefixed names (clf__C); the estimator
        # itself needs them stripped.
        local = {k.split("__", 1)[1] if k.startswith("clf__") else k: v
                 for k, v in params.items()}
        try:
            estimator.set_params(**local)
        except Exception as exc:
            print(f"[warn] {name}: could not apply recorded params ({exc}); using defaults")

        pipe = make_feature_pipeline(scale=needs_scale)
        pipe.steps.append(("clf", estimator))
        pipe.fit(X_train, y_train)

        prob = pipe.predict_proba(X_test)[:, 1]
        threshold = float(metrics["thresholds"][name]["fbeta2"])
        m = classification_metrics(y_test, prob, threshold)

        path = out_dir / f"{slug(name)}.joblib"
        joblib.dump({
            "pipeline": pipe,
            "model_name": name,
            "threshold": threshold,
            "best_params": local,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "data_source": metrics["dataset"]["source"],
            "is_synthetic": metrics["dataset"]["is_synthetic"],
        }, path)

        saved = joblib.load(path)
        assert hasattr(saved["pipeline"], "predict_proba")

        recorded = metrics["test"][name]
        delta = abs(m["roc_auc"] - recorded["roc_auc"])
        rows.append({
            "model": name,
            "file": path.name,
            "threshold": threshold,
            "roc_auc": round(m["roc_auc"], 4),
            "recall": round(m["recall"], 4),
            "auc_delta_vs_metrics_json": round(delta, 8),
            "matches_recorded": delta < 1e-6,
        })
        print(f"[saved] {name:<22} AUC {m['roc_auc']:.4f}  delta={delta:.2e}  -> {path.name}")

    table = pd.DataFrame(rows)
    table.to_csv(out_dir / "candidates_index.csv", index=False)
    print("\n" + table.to_string(index=False))
    ok = bool(table["matches_recorded"].all())
    print(f"\nAll models reproduce recorded metrics: {ok}")
    print(f"Saved {len(table)} model bundles to {out_dir}")


if __name__ == "__main__":
    main()

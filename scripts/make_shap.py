"""Compute SHAP values for the saved model and store them as an artefact.

    python scripts/make_shap.py                # 100 rows, model-agnostic
    python scripts/make_shap.py --rows 200

Why a separate script? SHAP on a non-tree model uses ``PermutationExplainer``,
which costs ``rows x evals x background`` model calls. Keeping it out of the
training loop means training stays fast and the expensive explanation is an
explicit, bounded, reproducible step that can be re-run on its own.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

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
from floodrisk.explain import HAS_SHAP, shap_summary  # noqa: E402
from floodrisk.predict import FloodRiskPredictor  # noqa: E402
from floodrisk.preprocessing import load_and_clean  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=100,
                        help="rows to explain (cost grows linearly)")
    args = parser.parse_args()

    if not HAS_SHAP:
        raise SystemExit("shap is not installed. Run: pip install shap")
    if not METRICS_PATH.exists():
        raise SystemExit("Train first: python scripts/run_training.py")

    predictor = FloodRiskPredictor.load()
    df = load_and_clean(CLEAN_DATASET_PATH, verbose=False)
    X = df.drop(columns=[TARGET])
    y = df[TARGET]

    # Same split parameters as training, so we explain held-out rows.
    _, X_test, _, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, stratify=y, random_state=RANDOM_STATE)

    print(f"[shap] model: {predictor.model_name} | explaining {args.rows} rows")
    result = shap_summary(predictor.pipeline, X_test, max_rows=args.rows,
                          path=MODELS_DIR.parent / "reports" / "figures"
                          / "18_shap_summary.png")
    if result is None:
        raise SystemExit("[shap] not available for this model/backend")

    table = result["table"]
    table.to_csv(MODELS_DIR / "shap_importance.csv", index=False)

    metrics = json.loads(METRICS_PATH.read_text())
    metrics["shap_method"] = result["method"]
    metrics["shap_importance"] = table.head(15).round(6).to_dict(orient="records")
    metrics["shap_rows_explained"] = int(min(args.rows, len(X_test)))
    METRICS_PATH.write_text(json.dumps(metrics, indent=2))

    print(f"[shap] method: {result['method']}")
    print(f"[shap] figure: {result['figure']}")
    print(table.head(10).round(5).to_string(index=False))


if __name__ == "__main__":
    main()

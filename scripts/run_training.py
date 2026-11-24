"""Train, tune, evaluate and compare every algorithm; save the winning model.

    python scripts/run_training.py
    python scripts/run_training.py --data data/raw/flood_risk_real.csv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from floodrisk.compare import build_comparison_table, key_findings, to_markdown  # noqa: E402
from floodrisk.config import CLEAN_DATASET_PATH, MODELS_DIR, REPORTS_DIR  # noqa: E402
from floodrisk.preprocessing import load_and_clean  # noqa: E402
from floodrisk.train import train_all  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default=None,
                        help="cleaned CSV to train on (default: data/processed/flood_risk_clean.csv)")
    args = parser.parse_args()

    path = Path(args.data) if args.data else CLEAN_DATASET_PATH
    if not path.exists():
        raise SystemExit(f"{path} not found. Run `python scripts/build_dataset.py` first.")

    print(f"[train] dataset: {path}")
    df = load_and_clean(path, verbose=False)
    result = train_all(df, verbose=True)

    table = build_comparison_table(result["metrics"])
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    md = ["# Model Comparison (held-out test set)", "",
          "Ranking rule: `0.40*recall + 0.25*F1 + 0.25*ROC-AUC + 0.10*precision`", "",
          to_markdown(table), "", "## Key findings", ""]
    md += [f"- {line}" for line in key_findings(table)]
    (REPORTS_DIR / "model_comparison.md").write_text("\n".join(md), encoding="utf-8")
    (MODELS_DIR / "model_comparison.md").write_text("\n".join(md), encoding="utf-8")

    print("\n" + "=" * 70)
    print("MODEL COMPARISON (test set)")
    print("=" * 70)
    print(to_markdown(table))
    print("\nKey findings")
    for line in key_findings(table):
        print(" -", line)
    print(f"\n[saved] model  -> {MODELS_DIR / 'flood_risk_pipeline.joblib'}")
    print(f"[saved] metrics-> {MODELS_DIR / 'metrics.json'}")
    print(f"[saved] report -> {REPORTS_DIR / 'model_comparison.md'}")


if __name__ == "__main__":
    main()

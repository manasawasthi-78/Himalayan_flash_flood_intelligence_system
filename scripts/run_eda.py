"""Run exploratory data analysis and print the numbers a report needs.

    python scripts/run_eda.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from floodrisk import eda  # noqa: E402
from floodrisk.config import CLEAN_DATASET_PATH, REPORTS_DIR, TARGET  # noqa: E402
from floodrisk.preprocessing import load_and_clean  # noqa: E402


def main() -> None:
    if not CLEAN_DATASET_PATH.exists():
        raise SystemExit("Run `python scripts/build_dataset.py` first.")
    df = load_and_clean(CLEAN_DATASET_PATH, verbose=False)
    result = eda.run_all(df)

    out = {
        "summary": result["summary"],
        "top_spearman_correlations_with_target": result["top_correlations"],
        "missingness": result["missingness"].to_dict(orient="records"),
        "figures": result["figures"],
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "eda_summary.json").write_text(json.dumps(out, indent=2))

    s = result["summary"]
    print("=" * 62)
    print("EDA SUMMARY")
    print("=" * 62)
    print(f"rows                : {s['rows']:,}")
    print(f"modelled features   : {s['features_modelled']}")
    print(f"positives / rate    : {s['positives']:,} ({s['positive_rate']:.2%})")
    print(f"imbalance ratio     : 1 : {s['imbalance_ratio']:.2f}")
    print(f"stations            : {s['locations']}")
    print(f"date range          : {s['date_range'][0]} -> {s['date_range'][1]}")
    print(f"missing cells       : {s['missing_cells']:,}")
    print(f"data source         : {s['source']}  (synthetic={s['is_synthetic']})")
    print("-" * 62)
    print("Strongest Spearman correlations with the target:")
    for k, v in result["top_correlations"].items():
        print(f"  {k:<32} {v:+.3f}")
    print("-" * 62)
    print("Flood rate by prediction window (lead time):")
    print(df.groupby("prediction_window_hr")[TARGET].agg(["mean", "size"]).round(3).to_string())
    print("-" * 62)
    print(f"{len(result['figures'])} figures written to reports/figures/")
    for name, path in result["figures"].items():
        print(f"  {name:<26} {path}")


if __name__ == "__main__":
    main()

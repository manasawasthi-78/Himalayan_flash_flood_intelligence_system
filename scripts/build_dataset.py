"""Build the dataset: raw (simulated, dirtied) -> cleaned -> data dictionary.

Usage
-----
    python scripts/build_dataset.py
    python scripts/build_dataset.py --rows-per-location 200 --seed 7
    python scripts/build_dataset.py --validate data/raw/flood_risk_real.csv
    python scripts/build_dataset.py --from-real data/raw/flood_risk_real.csv

The first mode generates the clearly-labelled SIMULATED development dataset.
The last two modes audit a real merged dataset against the schema and clean it
into ``data/processed/flood_risk_clean.csv``.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402

from floodrisk.config import (  # noqa: E402
    DATA_DICTIONARY,
    DATA_PROCESSED,
    DATA_RAW,
    DATA_REFERENCE,
    FEATURE_RATIONALE,
    LOCATIONS_PATH,
    RAW_DATASET_PATH,
    TARGET,
)
from floodrisk.data_generation import generate_synthetic_dataset, locations_frame  # noqa: E402
from floodrisk.data_sources import (  # noqa: E402
    merge_recipe,
    validate_canonical_dataset,
    write_canonical_template,
)
from floodrisk.preprocessing import load_and_clean, save_clean  # noqa: E402


def write_data_dictionary(rows: int, positive_rate: float, source: str) -> Path:
    """Markdown data dictionary + per-feature rationale (deliverable #2)."""
    lines = [
        "# Data Dictionary",
        "",
        f"**Rows:** {rows:,} &nbsp;|&nbsp; **Positive rate:** {positive_rate:.1%} "
        f"&nbsp;|&nbsp; **Source:** {source}",
        "",
        "> If `is_synthetic = 1`, every row is **simulated** by a physics-informed",
        "> process (see `docs/PROVENANCE.md`). It must never be described as a real",
        "> observation.",
        "",
        "## Columns",
        "",
        "| Column | Type | Unit / values | Description |",
        "| --- | --- | --- | --- |",
    ]
    for col, dtype, desc in DATA_DICTIONARY:
        unit = FEATURE_RATIONALE.get(col, ("-", ""))[0]
        lines.append(f"| `{col}` | {dtype} | {unit} | {desc} |")

    lines += ["", "## Why each feature matters for flash floods", ""]
    for col, (_unit, why) in FEATURE_RATIONALE.items():
        lines.append(f"**`{col}`** -- {why}")
        lines.append("")

    lines += [
        "## Engineered features",
        "",
        "| Feature | Formula | Physical meaning |",
        "| --- | --- | --- |",
        "| `runoff_index` | cumulative_rainfall x runoff_coefficient(land_cover) | rain that "
        "actually becomes surface runoff |",
        "| `saturation_pressure` | soil_moisture x cumulative_rainfall / 100 | how much rain "
        "falls onto already-wet soil |",
        "| `concentration_time_hr` | (river_distance_km) / (0.35 + 0.08 x slope) | proxy for how "
        "fast water reaches the channel |",
        "| `flashiness_index` | rainfall_intensity x slope / 10 | steep + intense = flash flood |",
        "| `antecedent_wetness` | prev_7day_rain / (soil_moisture + 1) | catchment priming |",
        "| `month_sin`, `month_cos` | sin/cos(2*pi*month/12) | cyclical seasonality, keeps "
        "December adjacent to January |",
        "",
        "## Label definition",
        "",
        f"`{TARGET}` = 1 if a flash flood is observed at the location **within** "
        "`prediction_window_hr` hours of the issue time, else 0. The label is binary "
        "by construction: risk *levels* (Low/Moderate/High) are a dashboard "
        "interpretation of the probability, not a third class.",
    ]
    path = DATA_REFERENCE / "data_dictionary.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows-per-location", type=int, default=120)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--validate", metavar="CSV", help="audit a real dataset against the schema")
    parser.add_argument("--from-real", metavar="CSV", help="clean a real dataset for training")
    args = parser.parse_args()

    DATA_RAW.mkdir(parents=True, exist_ok=True)
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    DATA_REFERENCE.mkdir(parents=True, exist_ok=True)

    if args.validate:
        df = pd.read_csv(args.validate)
        report = validate_canonical_dataset(df)
        print(report.to_string(index=False))
        report.to_csv(DATA_REFERENCE / "real_dataset_validation.csv", index=False)
        return

    if args.from_real:
        df = pd.read_csv(args.from_real)
        save_clean(load_and_clean(args.from_real))
        write_data_dictionary(len(df), float(df[TARGET].mean()),
                              "REAL OBSERVATION (merged public datasets)")
        return

    # ---------------- simulated development dataset -------------------- #
    print("[build] generating SIMULATED dataset "
          f"({args.rows_per_location} rows x 14 stations, seed {args.seed})")
    raw = generate_synthetic_dataset(n_per_location=args.rows_per_location, seed=args.seed)
    raw.to_csv(RAW_DATASET_PATH, index=False)
    print(f"[build] raw  -> {RAW_DATASET_PATH}  ({len(raw):,} rows, "
          f"{raw[TARGET].mean():.1%} positives)")

    clean = load_and_clean(RAW_DATASET_PATH)
    save_clean(clean)

    stations = locations_frame()
    stations.to_csv(LOCATIONS_PATH, index=False)

    write_canonical_template()
    dd = write_data_dictionary(len(clean), float(clean[TARGET].mean()),
                               "PHYSICS-INFORMED SIMULATION (development only)")
    (DATA_REFERENCE / "merge_recipe.txt").write_text(merge_recipe(), encoding="utf-8")

    meta = {
        "rows_raw": int(len(raw)),
        "rows_clean": int(len(clean)),
        "positive_rate": round(float(clean[TARGET].mean()), 4),
        "stations": int(clean["location_name"].nunique()),
        "is_synthetic": True,
        "seed": args.seed,
        "note": "SIMULATED DATA. Not real observations. See docs/PROVENANCE.md.",
    }
    (DATA_PROCESSED / "dataset_meta.json").write_text(json.dumps(meta, indent=2))
    print(f"[build] dictionary -> {dd}")
    print("[build] NOTE: this dataset is simulated. See docs/PROVENANCE.md.")


if __name__ == "__main__":
    main()

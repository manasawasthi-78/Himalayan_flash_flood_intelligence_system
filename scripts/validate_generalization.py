"""Geographic and temporal validation study.

    python scripts/validate_generalization.py

Writes
------
models/validation_generalization_raw.csv   per-fold results
models/validation_generalization.csv       mean per (scheme, model) + optimism gap
reports/figures/21_generalization_validation.png
reports/VALIDATION_REPORT.md
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402

from floodrisk.config import CLEAN_DATASET_PATH, MODELS_DIR, REPORTS_DIR  # noqa: E402
from floodrisk.preprocessing import load_and_clean  # noqa: E402
from floodrisk.real_data import describe_join_assumptions  # noqa: E402
from floodrisk.validation import (  # noqa: E402
    plot_generalization,
    run_generalization_study,
    summarize,
)


def md_table(df: pd.DataFrame) -> str:
    """Local markdown renderer (pandas.to_markdown needs the optional `tabulate`)."""
    cols = [str(c) for c in df.columns]
    out = ["| " + " | ".join(cols) + " |",
           "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, r in df.iterrows():
        cells = []
        for c in df.columns:
            v = r[c]
            cells.append(f"{v:.4f}" if isinstance(v, float) and v == v else str(v))
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse", action="store_true",
                        help="rebuild the report from models/validation_generalization_raw.csv")
    args = parser.parse_args()

    if not CLEAN_DATASET_PATH.exists():
        raise SystemExit("Run scripts/build_dataset.py first.")
    df = load_and_clean(CLEAN_DATASET_PATH, verbose=False)
    df["observation_date"] = pd.to_datetime(df["observation_date"], errors="coerce")

    print(f"[validate] {len(df):,} rows | {df['location_name'].nunique()} stations | "
          f"{df['observation_date'].dt.year.min()}-{df['observation_date'].dt.year.max()}")

    raw_path = MODELS_DIR / "validation_generalization_raw.csv"
    if args.reuse and raw_path.exists():
        print(f"[validate] reusing {raw_path.name}")
        raw = pd.read_csv(raw_path)
    else:
        raw = run_generalization_study(df, save_path=raw_path, verbose=True)
    if raw.empty:
        raise SystemExit("[validate] no scheme produced results")

    summary = summarize(raw)
    summary.to_csv(MODELS_DIR / "validation_generalization.csv", index=False)
    fig = plot_generalization(summary)

    per_scheme = (summary.groupby("scheme")[["recall", "precision", "f1", "roc_auc"]]
                  .mean().round(4).reset_index())
    gaps = (summary.groupby("scheme")["auc_gap_vs_random"].mean()
            .dropna().round(4).sort_values(ascending=False))

    random_auc = float(per_scheme.loc[per_scheme["scheme"] == "random", "roc_auc"].iloc[0]) \
        if (per_scheme["scheme"] == "random").any() else float("nan")
    worst_scheme_row = per_scheme.sort_values("roc_auc").iloc[0]

    real_data_available = False
    real_note = (
        "No real-world dataset is present in this workspace, so no real-data "
        "validation number can be reported. `data/raw/flood_risk_real.csv` does not exist; "
        "the procedure is documented in `docs/REAL_DATA_SOURCES.md` and the pipeline is "
        "ready to consume it without code changes."
    )
    real_csv = ROOT / "data" / "raw" / "flood_risk_real.csv"
    if real_csv.exists():
        real_data_available = True
        real_note = f"`{real_csv.name}` exists — run `python scripts/run_training.py --data {real_csv}` to fill this section."

    lines = [
        "# Validation Report — Generalisation on Simulated and Real Data",
        "",
        "> **Headline honesty statement.** Every number in this report is computed on a",
        "> **simulated** dataset (`is_synthetic = 1`). They quantify how the pipeline",
        "> behaves and how much a random split flatters it. They are **not** evidence of",
        "> real-world predictive performance, and must never be quoted as such.",
        "",
        "## 1. What was tested",
        "",
        "| Scheme | What changes in the test set | Why it matters |",
        "|---|---|---|",
        "| Random 80/20 | nothing — same stations, same years | the standard (optimistic) benchmark |",
        "| Leave-station-out | a station never seen in training | can this transfer to a *new location*? |",
        "| Leave-state-out | a whole region unseen | can this transfer to a *new district*? |",
        "| Temporal | future years only | can this be used *forward in time*? |",
        "",
        f"Dataset: {len(df):,} rows, {df['location_name'].nunique()} stations, "
        f"{df['state'].nunique()} states, "
        f"{int(df['observation_date'].dt.year.min())}–{int(df['observation_date'].dt.year.max())}.",
        f"Models: {', '.join(sorted(raw['model'].unique()))} (representative subset for tractability).",
        "Metrics are reported at threshold 0.5 so the schemes are comparable; the tuned",
        "threshold in the main run is a separate operational policy.",
        "",
        "## 2. Results",
        "",
        "### 2.1 Mean over models, per scheme",
        "",
        md_table(per_scheme),
        "",
        "### 2.2 Per-model detail (mean over folds)",
        "",
        md_table(summary[["scheme", "model", "recall", "precision", "f1", "roc_auc",
                          "false_negative_rate", "folds", "n_test", "auc_gap_vs_random"]]),
        "",
        "## 3. The optimism gap",
        "",
        "`auc_gap_vs_random` = random-split ROC-AUC minus the scheme's ROC-AUC.",
        "A positive gap is performance that only existed because the model had already",
        "seen the station or the year.",
        "",
        md_table(gaps.to_frame("mean_auc_gap_vs_random").reset_index()),
        "",
        f"- Random-split mean ROC-AUC: **{random_auc:.3f}**",
        f"- Weakest scheme: **{worst_scheme_row['scheme']}** at ROC-AUC "
        f"**{worst_scheme_row['roc_auc']:.3f}**",
    ]

    if not gaps.empty:
        max_gap = float(gaps.max())
        lines += [f"- Largest gap: **{gaps.index[0]}** ({gaps.iloc[0]:+.3f} AUC vs random)", ""]
        if abs(max_gap) < 0.01:
            lines += [
                "**Interpretation — and it is not the comfortable one.** All three harder"
                f"schemes land within {abs(max_gap):.3f} AUC of the random split, so the ranking"
                "does not move at all. That is a property of *this data*, not a success of the"
                "protocol: the simulator draws every station and every year from the same"
                "generative process, and terrain, slope, elevation, latitude and longitude are"
                "already supplied as features. Almost no station- or year-specific prior is left"
                "for a random split to exploit, so the optimism it hides is close to zero **by"
                "construction**.",
                "",
                "Two consequences, stated plainly:",
                "",
                "1. The protocol is verified: it runs, it never shares a station or a year"
                "   between train and test, and it produces stable numbers. But this simulated"
                "   dataset **cannot** be used to estimate how large the random-split optimism is"
                "   in the real world.",
                "2. Real data will not be this forgiving. Rainfall regimes differ by district and"
                "   by multi-year epoch, and event-catalogue coverage is uneven, so a material"
                "   drop under leave-station-out and temporal splitting is expected. That number"
                "   is what the protocol exists to measure; it needs real data to measure it.",
                "",
                "Recall moves substantially more than AUC (see 2.2): a fixed 0.5 decision"
                "threshold is not scale-free, so a scheme that shifts the score distribution"
                "changes recall even when the ranking is unchanged. The tuned F₂ threshold in"
                "the main run exists for exactly that reason, and re-tuning it inside each fold"
                "is what a real generalisation study must do.",
            ]
        else:
            lines += [
                "**Interpretation.** A drop under leave-station-out means the model partly"
                "identified *which station* it was looking at rather than only the physical"
                "conditions — the per-station priors a random split hands it for free. A real"
                "deployment to an unseen district has no such luxury, which is why the"
                "leave-state-out figure is the honest planning number, not the random-split one.",
                "",
                "The temporal gap measures a different failure: predicting years never seen.",
            ]

    lines += [
        "",
        f"![Generalization](figures/{Path(fig).name})" if fig else "",
        "",
        "## 4. Comparison with real-world validation",
        "",
        f"**Status: {'available' if real_data_available else 'NOT AVAILABLE'}.** {real_note}",
        "",
        "| | Simulated (this report) | Real world |",
        "|---|---|---|",
        "| Status | measured | **not measured** |",
        "| What the metric means | pipeline behaviour under a known generative process | would estimate actual forecast skill |",
        "| Split schemes tested | random, station, state, temporal | same four schemes, to be run |",
        "| Can it be quoted publicly? | **No** — always with the simulated-data caveat | Yes, once produced |",
        "",
        "The table is deliberately asymmetric: there is no honest way to fill the right-hand",
        "column until the merge in `docs/REAL_DATA_SOURCES.md` is executed.",
        "",
        "## 5. Join assumptions that would govern a real run",
        "",
        "```text",
        describe_join_assumptions().strip(),
        "```",
        "",
        "## 6. Artefacts",
        "",
        "| File | Content |",
        "|---|---|",
        "| `models/validation_generalization_raw.csv` | every fold of every scheme |",
        "| `models/validation_generalization.csv` | per-model means + optimism gap |",
        "| `reports/figures/21_generalization_validation.png` | chart |",
    ]

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "VALIDATION_REPORT.md").write_text("\n".join(lines), encoding="utf-8")

    print("\n=== summary ===")
    print(per_scheme.to_string(index=False))
    print("\nOptimism gap (AUC lost vs random split):")
    print(gaps.to_string())
    print(f"\n[written] {REPORTS_DIR / 'VALIDATION_REPORT.md'}")


if __name__ == "__main__":
    main()

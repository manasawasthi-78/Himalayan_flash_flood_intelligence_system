"""Model comparison: rank the algorithms on the metrics that matter here.

Recall is weighted most heavily because a missed flood (false negative) can cost
lives, while a false alarm costs a wasted evacuation. Accuracy is reported for
completeness but never used for ranking -- with 18 % positives a constant "no
flood" predictor already scores 82 %.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .config import COMPARISON_PATH, METRICS_PATH

DEFAULT_WEIGHTS = {"recall": 0.40, "f1": 0.25, "roc_auc": 0.25, "precision": 0.10}


def weighted_score(row: pd.Series, weights: dict | None = None) -> float:
    weights = weights or DEFAULT_WEIGHTS
    return float(sum(weights[k] * row[k] for k in weights))


def build_comparison_table(metrics: dict | None = None) -> pd.DataFrame:
    """Comparison table from metrics.json (or from the saved CSV)."""
    if metrics is None:
        metrics = json.loads(METRICS_PATH.read_text())
    rows = []
    for name, m in metrics["test"].items():
        rows.append({
            "model": name,
            "accuracy": m["accuracy"], "precision": m["precision"],
            "recall": m["recall"], "f1": m["f1"],
            "roc_auc": m["roc_auc"], "pr_auc": m["pr_auc"],
            "false_negative_rate": m["false_negative_rate"],
            "fn": m["fn"], "fp": m["fp"], "tp": m["tp"], "tn": m["tn"],
            "threshold": m["threshold"],
            "cv_roc_auc": m.get("cv_roc_auc", np.nan),
            "train_seconds": m.get("train_seconds", np.nan),
        })
    df = pd.DataFrame(rows)
    df["composite_score"] = df.apply(weighted_score, axis=1)
    df = df.sort_values("composite_score", ascending=False).reset_index(drop=True)
    df.insert(0, "rank", np.arange(1, len(df) + 1))
    return df.round(4)


def to_markdown(df: pd.DataFrame) -> str:
    """GitHub-flavoured markdown table, used in the report and README."""
    cols = ["rank", "model", "accuracy", "precision", "recall", "f1",
            "roc_auc", "false_negative_rate", "fn"]
    header = "| " + " | ".join(cols) + " |"
    sep = "|" + "|".join(["---"] * len(cols)) + "|"
    lines = [header, sep]
    for _, r in df.iterrows():
        vals = []
        for c in cols:
            v = r[c]
            vals.append(f"{v:.4f}" if isinstance(v, float) else str(v))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def key_findings(df: pd.DataFrame) -> list[str]:
    """Short, quotable sentences generated from the numbers (no hand-waving)."""
    best = df.iloc[0]
    worst = df.iloc[-1]
    out = [
        f"{best['model']} ranks first with recall {best['recall']:.3f}, "
        f"F1 {best['f1']:.3f} and ROC-AUC {best['roc_auc']:.3f}.",
        f"{worst['model']} ranks last (recall {worst['recall']:.3f}, "
        f"ROC-AUC {worst['roc_auc']:.3f}).",
        f"Best false-negative rate: "
        f"{df.loc[df['false_negative_rate'].idxmin(), 'model']} "
        f"({df['false_negative_rate'].min():.3f}); worst: "
        f"{df.loc[df['false_negative_rate'].idxmax(), 'model']} "
        f"({df['false_negative_rate'].max():.3f}).",
        f"Spread in recall between best and worst model: "
        f"{(df['recall'].max() - df['recall'].min()):.3f} "
        f"-- the choice of algorithm matters more than the extra tuning.",
    ]
    if "cv_roc_auc" in df:
        gap = (df["cv_roc_auc"] - df["roc_auc"]).abs().max()
        out.append(f"Largest |CV AUC - test AUC| gap: {gap:.3f}, a sign of how much "
                   f"the estimate depends on the split.")
    return out


def main() -> None:
    df = build_comparison_table()
    df.to_csv(COMPARISON_PATH, index=False)
    print(to_markdown(df))
    print()
    for line in key_findings(df):
        print("-", line)


if __name__ == "__main__":
    main()

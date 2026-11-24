"""Evaluation: metrics, confusion matrix, ROC/AUC, false negatives, lead time.

Metric intuition (keep this beside you in the viva)
---------------------------------------------------
For a flood warning system the four cells of the confusion matrix cost very
different amounts:

                 predicted: no flood   predicted: flood
actual flood     FALSE NEGATIVE (FN)   True Positive (TP)
actual no flood  True Negative (TN)    FALSE POSITIVE (FP)

* Recall    = TP / (TP + FN)  -- of all real floods, how many did we catch?
* Precision = TP / (TP + FP)  -- of all our alarms, how many were real?
* F1        = harmonic mean of precision and recall.
* FNR       = FN / (TP + FN)  = 1 - Recall.  A 20 % FNR means one flood in five
              is missed. This is the number to minimise.
* ROC-AUC   = probability that a randomly chosen flood gets a higher score than
              a randomly chosen non-flood. Threshold-free, imbalance-blind.
* PR-AUC    = area under precision-recall curve. Better than ROC-AUC when the
              positive class is rare.
* Accuracy is deliberately *not* the headline metric: predicting "no flood"
              always would score ~82 % accuracy on this data while being useless.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

from .config import FIGURES_DIR, TARGET
from .style import PALETTE, save

METRIC_COLUMNS = ["accuracy", "precision", "recall", "f1", "roc_auc",
                  "pr_auc", "false_negative_rate"]


# --------------------------------------------------------------------------- #
# Core metrics
# --------------------------------------------------------------------------- #
def classification_metrics(y_true, y_prob, threshold: float = 0.5) -> dict:
    """All metrics for one model at one decision threshold."""
    y_true = np.asarray(y_true).astype(int)
    y_prob = np.asarray(y_prob, dtype=float)
    y_pred = (y_prob >= threshold).astype(int)

    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    both_classes = len(np.unique(y_true)) > 1

    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_true, y_prob)) if both_classes else float("nan"),
        "pr_auc": float(average_precision_score(y_true, y_prob)) if both_classes else float("nan"),
        "false_negative_rate": float(fn / (fn + tp)) if (fn + tp) else float("nan"),
        "false_positive_rate": float(fp / (fp + tn)) if (fp + tn) else float("nan"),
        "specificity": float(tn / (tn + fp)) if (tn + fp) else float("nan"),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
        "threshold": float(threshold),
        "n": int(len(y_true)),
        "positives": int(y_true.sum()),
    }


def threshold_curve(y_true, y_prob) -> pd.DataFrame:
    """Precision / recall / F-beta as a function of the decision threshold."""
    thresholds = np.round(np.arange(0.05, 0.96, 0.01), 2)
    rows = []
    beta_sq = 4.0                                 # beta=2 -> beta^2 = 4
    for t in thresholds:
        m = classification_metrics(y_true, y_prob, t)
        rows.append({"threshold": t, "precision": m["precision"], "recall": m["recall"],
                     "f1": m["f1"],
                     "fbeta2": _fbeta(m["precision"], m["recall"], beta_sq),
                     "false_negative_rate": m["false_negative_rate"]})
    return pd.DataFrame(rows)


def _fbeta(precision: float, recall: float, beta_sq: float) -> float:
    if precision + recall == 0:
        return 0.0
    return (1 + beta_sq) * precision * recall / (beta_sq * precision + recall)


def best_threshold_fbeta(y_true, y_prob, beta: float = 2.0) -> tuple[float, float]:
    """Threshold that maximises F-beta (beta=2 favours recall)."""
    curve = threshold_curve(y_true, y_prob)
    beta_sq = beta ** 2
    scores = curve.apply(lambda r: _fbeta(r["precision"], r["recall"], beta_sq), axis=1)
    i = int(scores.idxmax())
    return float(curve.loc[i, "threshold"]), float(scores.loc[i])


def threshold_for_recall(y_true, y_prob, target_recall: float = 0.90) -> float:
    """Highest threshold that still reaches ``target_recall`` (keeps precision)."""
    curve = threshold_curve(y_true, y_prob).sort_values("threshold", ascending=False)
    ok = curve[curve["recall"] >= target_recall]
    if ok.empty:
        return 0.05
    return float(ok.iloc[0]["threshold"])


# --------------------------------------------------------------------------- #
# Figures
# --------------------------------------------------------------------------- #
def plot_confusion_matrix(y_true, y_prob, threshold: float, title: str, path=None) -> str:
    y_pred = (np.asarray(y_prob) >= threshold).astype(int)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    fig, ax = plt.subplots(figsize=(4.4, 3.8))
    im = ax.imshow(cm, cmap="Blues")
    labels = [["TN", "FP"], ["FN", "TP"]]
    for i in range(2):
        for j in range(2):
            ax.text(j, i, f"{labels[i][j]}\n{cm[i, j]:,}", ha="center", va="center",
                    fontsize=11, fontweight="bold",
                    color="white" if cm[i, j] > cm.max() / 2 else "#20303f")
    ax.set_xticks([0, 1]); ax.set_yticks([0, 1])
    ax.set_xticklabels(["Pred: no flood", "Pred: flood"])
    ax.set_yticklabels(["Actual: no flood", "Actual: flood"])
    ax.set_title(f"{title}\n(threshold = {threshold:.2f})", fontsize=10)
    ax.grid(False)
    fig.colorbar(im, ax=ax, shrink=0.8)
    return save(fig, path or FIGURES_DIR / "10_confusion_matrix.png")


def plot_roc_curves(y_true, probs: dict[str, np.ndarray], path=None) -> str:
    fig, ax = plt.subplots(figsize=(6.4, 5.4))
    for name, prob in probs.items():
        fpr, tpr, _ = roc_curve(y_true, prob)
        auc = roc_auc_score(y_true, prob)
        ax.plot(fpr, tpr, lw=1.8, label=f"{name} (AUC = {auc:.3f})")
    ax.plot([0, 1], [0, 1], "k--", lw=1, label="Random guess (0.500)")
    ax.set_xlabel("False Positive Rate (false alarms)")
    ax.set_ylabel("True Positive Rate (Recall)")
    ax.set_title("ROC curves -- test set")
    ax.legend(fontsize=7.5, loc="lower right")
    return save(fig, path or FIGURES_DIR / "11_roc_curves.png")


def plot_pr_curves(y_true, probs: dict[str, np.ndarray], path=None) -> str:
    fig, ax = plt.subplots(figsize=(6.4, 5.4))
    baseline = float(np.mean(y_true))
    for name, prob in probs.items():
        prec, rec, _ = precision_recall_curve(y_true, prob)
        ap = average_precision_score(y_true, prob)
        ax.plot(rec, prec, lw=1.8, label=f"{name} (AP = {ap:.3f})")
    ax.axhline(baseline, color="k", ls="--", lw=1,
               label=f"No-skill baseline ({baseline:.2f})")
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_title("Precision-Recall curves -- test set")
    ax.legend(fontsize=7.5)
    return save(fig, path or FIGURES_DIR / "12_pr_curves.png")


def plot_threshold_analysis(y_true, y_prob, chosen: float, path=None) -> str:
    curve = threshold_curve(y_true, y_prob)
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.plot(curve["threshold"], curve["precision"], label="Precision", color=PALETTE["no_flood"])
    ax.plot(curve["threshold"], curve["recall"], label="Recall", color=PALETTE["flood"])
    ax.plot(curve["threshold"], curve["f1"], label="F1", color=PALETTE["neutral"], ls="--")
    ax.axvline(chosen, color=PALETTE["accent"], lw=2,
               label=f"Chosen threshold = {chosen:.2f}")
    ax.set_xlabel("decision threshold")
    ax.set_ylabel("score")
    ax.set_title("Why 0.5 is not always the right cut-off")
    ax.legend(fontsize=8)
    return save(fig, path or FIGURES_DIR / "13_threshold_analysis.png")


def plot_model_comparison(table: pd.DataFrame, path=None) -> str:
    metrics = ["recall", "precision", "f1", "roc_auc"]
    plot_df = table.set_index("model")[metrics]
    fig, ax = plt.subplots(figsize=(10, 4.6))
    plot_df.plot(kind="bar", ax=ax, width=0.78,
                 color=[PALETTE["flood"], PALETTE["no_flood"],
                        PALETTE["accent"], PALETTE["good"]])
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("score")
    ax.set_xlabel("")
    ax.set_title("Model comparison on the held-out test set")
    ax.legend(ncol=4, fontsize=8, loc="lower right")
    ax.tick_params(axis="x", rotation=18)
    for c in ax.containers:
        ax.bar_label(c, fmt="%.2f", fontsize=6, padding=2)
    return save(fig, path or FIGURES_DIR / "14_model_comparison.png")


def plot_lead_time(lead_df: pd.DataFrame, path=None) -> str:
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(lead_df["prediction_window_hr"], lead_df["recall"], marker="o",
            color=PALETTE["flood"], label="Recall")
    if "roc_auc" in lead_df:
        ax.plot(lead_df["prediction_window_hr"], lead_df["roc_auc"], marker="s",
                color=PALETTE["no_flood"], label="ROC-AUC")
    ax.plot(lead_df["prediction_window_hr"], lead_df["precision"], marker="^",
            color=PALETTE["accent"], label="Precision")
    ax.set_xlabel("prediction window / lead time (hours)")
    ax.set_ylabel("score")
    ax.set_xticks(lead_df["prediction_window_hr"])
    ax.set_title("Lead-time evaluation: does skill survive longer windows?")
    ax.legend(fontsize=8)
    return save(fig, path or FIGURES_DIR / "15_lead_time.png")


# --------------------------------------------------------------------------- #
# Analyses
# --------------------------------------------------------------------------- #
def lead_time_table(df: pd.DataFrame, y_prob, threshold: float) -> pd.DataFrame:
    """Metrics per prediction window -- the honest lead-time analysis."""
    work = df[["prediction_window_hr", TARGET]].copy()
    work["prob"] = np.asarray(y_prob)
    rows = []
    for window, group in work.groupby("prediction_window_hr"):
        m = classification_metrics(group[TARGET], group["prob"], threshold)
        rows.append({"prediction_window_hr": int(window), "n": m["n"],
                     "positives": m["positives"], "recall": m["recall"],
                     "precision": m["precision"], "f1": m["f1"],
                     "roc_auc": m["roc_auc"],
                     "false_negative_rate": m["false_negative_rate"]})
    return pd.DataFrame(rows).sort_values("prediction_window_hr").reset_index(drop=True)


def false_negative_analysis(df: pd.DataFrame, y_prob, threshold: float,
                            profile_cols: list[str] | None = None) -> dict:
    """Who gets missed? Compare missed floods against caught floods.

    A false negative here is the expensive error: the model said "no flood" and
    a flood happened. If missed events cluster at, say, small cumulative rainfall
    or low soil moisture, the model has learned a threshold that is too timid and
    the decision threshold should be lowered.
    """
    profile_cols = profile_cols or ["cumulative_rainfall_mm", "rainfall_intensity_mm_hr",
                                    "soil_moisture_pct", "slope_deg", "river_proximity_m",
                                    "prev_rainfall_history_mm", "prediction_window_hr"]
    work = df.copy()
    work["prob"] = np.asarray(y_prob)
    work["pred"] = (work["prob"] >= threshold).astype(int)

    fn = work[(work[TARGET] == 1) & (work["pred"] == 0)]
    tp = work[(work[TARGET] == 1) & (work["pred"] == 1)]
    fp = work[(work[TARGET] == 0) & (work["pred"] == 1)]

    profile = pd.DataFrame({
        "metric": ["count", *profile_cols],
        "missed_floods_FN": [len(fn)] + [round(float(fn[c].mean()), 2) for c in profile_cols],
        "caught_floods_TP": [len(tp)] + [round(float(tp[c].mean()), 2) for c in profile_cols],
        "false_alarms_FP": [len(fp)] + [round(float(fp[c].mean()), 2) for c in profile_cols],
    })

    by_location = (fn.groupby("location_name").size().rename("missed_floods")
                     .to_frame()
                     .join(tp.groupby("location_name").size().rename("caught_floods"),
                           how="outer").fillna(0).astype(int))
    by_location["recall"] = (by_location["caught_floods"]
                             / by_location.sum(axis=1).replace(0, np.nan)).round(3)
    by_location = by_location.sort_values("missed_floods", ascending=False)

    by_window = (fn.groupby("prediction_window_hr").size()
                   .reset_index(name="missed_floods")
                   .rename(columns={"prediction_window_hr": "window"}))

    return {
        "count": int(len(fn)),
        "false_negative_rate": float(len(fn) / max(len(fn) + len(tp), 1)),
        "profile": profile,
        "by_location": by_location.reset_index(),
        "by_window": by_window,
        # most dangerous misses: real floods the model scored *lowest*
        "worst_cases": fn.sort_values("prob").head(15)[
            ["observation_date", "location_name", "state", "prediction_window_hr",
             "cumulative_rainfall_mm", "soil_moisture_pct", "slope_deg", "prob"]
        ].round(3).reset_index(drop=True),
    }


def location_risk_table(df: pd.DataFrame, y_prob, threshold: float) -> pd.DataFrame:
    """Location-wise risk output for the map and the report."""
    work = df[["location_name", "state", "latitude", "longitude", "elevation_m",
               "slope_deg", TARGET]].copy()
    work["flood_probability"] = np.asarray(y_prob)
    out = (work.groupby(["location_name", "state"])
           .agg(latitude=("latitude", "mean"),
                longitude=("longitude", "mean"),
                elevation_m=("elevation_m", "mean"),
                mean_slope_deg=("slope_deg", "mean"),
                mean_flood_probability=("flood_probability", "mean"),
                observed_flood_rate=(TARGET, "mean"),
                observations=(TARGET, "size"))
           .reset_index())
    out["predicted_alert_rate"] = (work.assign(a=(work["flood_probability"] >= threshold))
                                   .groupby(["location_name", "state"])["a"].mean()
                                   .values)
    out["mean_flood_probability"] = out["mean_flood_probability"].round(3)
    out["observed_flood_rate"] = out["observed_flood_rate"].round(3)
    out["predicted_alert_rate"] = out["predicted_alert_rate"].round(3)
    out["risk_rank"] = out["mean_flood_probability"].rank(ascending=False).astype(int)
    return out.sort_values("risk_rank").reset_index(drop=True)

"""Exploratory Data Analysis: what does the data look like before modelling?

Every function returns plain data (dict / DataFrame) *and* writes a figure, so
the same numbers can be quoted in the report and the same PNGs dropped into the
dashboard and the slide deck.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

from .config import CATEGORICAL_FEATURES, FIGURES_DIR, NUMERIC_FEATURES, TARGET
from .style import CLASS_COLORS, PALETTE, apply_style, save

apply_style()


def basic_summary(df: pd.DataFrame) -> dict:
    """Headline numbers used in the report and dashboard header."""
    target = df[TARGET]
    summary = {
        "rows": int(len(df)),
        "columns": int(df.shape[1]),
        "features_modelled": len(NUMERIC_FEATURES) + len(CATEGORICAL_FEATURES),
        "positives": int(target.sum()),
        "negatives": int((1 - target).sum()),
        "positive_rate": float(target.mean()),
        "imbalance_ratio": float((1 - target).sum() / max(target.sum(), 1)),
        "missing_cells": int(df.isna().sum().sum()),
        "locations": int(df["location_name"].nunique()),
        "date_range": [str(pd.to_datetime(df["observation_date"]).min().date()),
                       str(pd.to_datetime(df["observation_date"]).max().date())],
        "is_synthetic": bool(int(df.get("is_synthetic", pd.Series([0])).max())),
        "source": str(df.get("data_source", pd.Series(["unknown"])).iloc[0]),
    }
    return summary


def missingness_table(df: pd.DataFrame) -> pd.DataFrame:
    miss = df.isna().sum()
    out = pd.DataFrame({"column": miss.index, "missing": miss.values})
    out["missing_pct"] = (out["missing"] / len(df) * 100).round(2)
    return out[out["missing"] > 0].sort_values("missing_pct", ascending=False)


def plot_missingness(df: pd.DataFrame, path=None) -> str:
    table = missingness_table(df)
    fig, ax = plt.subplots(figsize=(7, 3.6))
    if table.empty:
        ax.text(0.5, 0.5, "No missing values", ha="center", va="center")
        ax.axis("off")
    else:
        sns.barplot(data=table, x="missing_pct", y="column",
                    hue="column", legend=False, palette="rocket", ax=ax)
        ax.set_xlabel("% of rows missing")
        ax.set_ylabel("")
        ax.set_title("Missing-value profile before imputation")
        for i, v in enumerate(table["missing_pct"]):
            ax.text(v + 0.15, i, f"{v:.1f}%", va="center", fontsize=8)
    return save(fig, path or FIGURES_DIR / "01_missing_values.png")


def plot_target_balance(df: pd.DataFrame, path=None) -> str:
    counts = df[TARGET].value_counts().sort_index()
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6))
    axes[0].bar(["No Flood (0)", "Flood (1)"], counts.values,
                color=[PALETTE["no_flood"], PALETTE["flood"]])
    for i, v in enumerate(counts.values):
        axes[0].text(i, v, f"{v}\n({v/len(df)*100:.1f}%)", ha="center", va="bottom", fontsize=9)
    axes[0].set_ylabel("rows")
    axes[0].set_ylim(0, counts.max() * 1.18)
    axes[0].set_title("Class balance")

    by_month = df.groupby("month")[TARGET].mean() * 100
    axes[1].plot(by_month.index, by_month.values, marker="o", color=PALETTE["flood"])
    axes[1].fill_between(by_month.index, by_month.values, color=PALETTE["flood"], alpha=0.15)
    axes[1].set_xticks(range(1, 13))
    axes[1].set_xlabel("month")
    axes[1].set_ylabel("flood rate (%)")
    axes[1].set_title("Flood rate by month (seasonality)")
    return save(fig, path or FIGURES_DIR / "02_class_balance.png")


def plot_feature_distributions(df: pd.DataFrame, path=None) -> str:
    cols = ["rainfall_intensity_mm_hr", "cumulative_rainfall_mm", "soil_moisture_pct",
            "slope_deg", "river_proximity_m", "prev_rainfall_history_mm",
            "drainage_density_km_per_km2", "humidity_pct"]
    fig, axes = plt.subplots(2, 4, figsize=(15, 6.4))
    for ax, col in zip(axes.ravel(), cols):
        for label, color, name in [(0, PALETTE["no_flood"], "No flood"),
                                   (1, PALETTE["flood"], "Flood")]:
            subset = df.loc[df[TARGET] == label, col].dropna()
            if not subset.empty:
                ax.hist(np.clip(subset, subset.quantile(0.01), subset.quantile(0.99)),
                        bins=35, alpha=0.6, density=True, color=color, label=name)
        ax.set_title(col, fontsize=9)
        ax.tick_params(labelsize=8)
    axes[0, 0].legend(fontsize=8)
    fig.suptitle("Feature distributions by class (1st-99th percentile clipped)",
                 fontweight="bold", y=1.02)
    return save(fig, path or FIGURES_DIR / "03_feature_distributions.png")


def plot_correlation(df: pd.DataFrame, path=None) -> str:
    num = df[NUMERIC_FEATURES + [TARGET]].select_dtypes("number")
    corr = num.corr(method="spearman")
    fig, ax = plt.subplots(figsize=(10.5, 8.2))
    mask = np.triu(np.ones_like(corr, dtype=bool), k=1)
    sns.heatmap(corr, mask=mask, annot=True, fmt=".2f", annot_kws={"size": 6.5},
                cmap="RdBu_r", center=0, vmin=-1, vmax=1, square=True,
                cbar_kws={"shrink": 0.75}, ax=ax)
    ax.set_title("Spearman correlation (features vs target, last row/column)")
    return save(fig, path or FIGURES_DIR / "04_correlation_heatmap.png")


def plot_class_boxplots(df: pd.DataFrame, path=None) -> str:
    cols = ["soil_moisture_pct", "slope_deg", "cumulative_rainfall_mm",
            "river_proximity_m", "drainage_density_km_per_km2", "prev_rainfall_history_mm"]
    fig, axes = plt.subplots(2, 3, figsize=(13, 6.6))
    for ax, col in zip(axes.ravel(), cols):
        sns.boxplot(data=df, x=TARGET, y=col, hue=TARGET, legend=False,
                    palette={0: PALETTE["no_flood"], 1: PALETTE["flood"]},
                    showfliers=False, ax=ax)
        ax.set_xticks([0, 1])
        ax.set_xticklabels(["No flood", "Flood"])
        ax.set_xlabel("")
        ax.set_title(col, fontsize=9)
    fig.suptitle("Feature separation between classes (outliers hidden)", fontweight="bold")
    return save(fig, path or FIGURES_DIR / "05_class_boxplots.png")


def plot_land_cover(df: pd.DataFrame, path=None) -> str:
    tab = (df.groupby("land_cover")[TARGET].agg(["mean", "count"])
             .sort_values("mean", ascending=False).reset_index())
    fig, ax1 = plt.subplots(figsize=(8.4, 3.8))
    sns.barplot(data=tab, x="land_cover", y="mean", hue="land_cover",
                legend=False, palette="flare", ax=ax1)
    ax1.set_ylabel("flood rate")
    ax1.set_xlabel("")
    ax1.set_title("Flood rate by land-cover class")
    ax1.tick_params(axis="x", rotation=18)
    for i, row in tab.iterrows():
        ax1.text(i, row["mean"], f"{row['mean']*100:.1f}%\n(n={int(row['count'])})",
                 ha="center", va="bottom", fontsize=7.5)
    ax1.set_ylim(0, tab["mean"].max() * 1.25)
    return save(fig, path or FIGURES_DIR / "06_land_cover.png")


def plot_location_risk(df: pd.DataFrame, path=None) -> str:
    tab = (df.groupby(["location_name", "state"])[TARGET]
             .agg(["mean", "count"]).reset_index()
             .sort_values("mean", ascending=False))
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    hue = tab["mean"]
    bars = ax.barh(tab["location_name"] + " (" + tab["state"] + ")", tab["mean"] * 100,
                   color=plt.get_cmap("YlOrRd")(0.25 + 0.6 * (hue / max(hue.max(), 1e-9))))
    ax.invert_yaxis()
    ax.set_xlabel("observed flood rate (%)")
    ax.set_title("Location-wise flood rate (hilly stations)")
    for bar, v in zip(bars, tab["mean"] * 100):
        ax.text(v + 0.4, bar.get_y() + bar.get_height() / 2, f"{v:.1f}%",
                va="center", fontsize=8)
    ax.set_xlim(0, tab["mean"].max() * 100 * 1.2)
    return save(fig, path or FIGURES_DIR / "07_location_risk.png")


def plot_rainfall_vs_flood(df: pd.DataFrame, path=None) -> str:
    fig, ax = plt.subplots(figsize=(7.6, 4.6))
    for label, color, name in [(0, PALETTE["no_flood"], "No flood"),
                               (1, PALETTE["flood"], "Flood")]:
        sub = df[df[TARGET] == label]
        ax.scatter(sub["cumulative_rainfall_mm"], sub["soil_moisture_pct"],
                   s=9, alpha=0.35, color=color, label=name, edgecolors="none")
    ax.set_xlabel("cumulative rainfall (mm)")
    ax.set_ylabel("soil moisture (%)")
    ax.set_xlim(0, df["cumulative_rainfall_mm"].quantile(0.99))
    ax.set_title("The dangerous corner: wet soil + heavy rain")
    ax.legend(markerscale=2)
    return save(fig, path or FIGURES_DIR / "08_rainfall_vs_soilmoisture.png")


def plot_window_effect(df: pd.DataFrame, path=None) -> str:
    tab = df.groupby("prediction_window_hr")[TARGET].mean() * 100
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.plot(tab.index, tab.values, marker="o", color=PALETTE["accent"], lw=2)
    ax.set_xlabel("prediction window (hours)")
    ax.set_ylabel("flood rate (%)")
    ax.set_title("Longer lead time = higher chance of a flood inside the window")
    ax.set_xticks(sorted(df["prediction_window_hr"].unique()))
    return save(fig, path or FIGURES_DIR / "09_window_effect.png")


def run_all(df: pd.DataFrame) -> dict:
    """Produce every EDA figure; return the summary + tables for the report."""
    summary = basic_summary(df)
    figures = {
        "missing_values": plot_missingness(df),
        "class_balance": plot_target_balance(df),
        "feature_distributions": plot_feature_distributions(df),
        "correlation": plot_correlation(df),
        "class_boxplots": plot_class_boxplots(df),
        "land_cover": plot_land_cover(df),
        "location_risk": plot_location_risk(df),
        "rainfall_vs_soilmoisture": plot_rainfall_vs_flood(df),
        "window_effect": plot_window_effect(df),
    }
    corr = df[NUMERIC_FEATURES + [TARGET]].select_dtypes("number").corr(method="spearman")
    top_corr = (corr[TARGET].drop(TARGET).sort_values(key=np.abs, ascending=False)
                .head(8).round(3).to_dict())
    return {"summary": summary,
            "missingness": missingness_table(df),
            "top_correlations": top_corr,
            "figures": figures}

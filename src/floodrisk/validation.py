"""Geographic and temporal validation: does the model generalise off its training sites?

Why this module exists
----------------------
A random 80/20 split puts the *same stations* and the *same years* in both halves.
The model can then score well by memorising "Joshimath in August is risky" rather
than by learning hydrology. Reporting that number as expected performance is
optimistic — for a new catchment it is wrong, and for a future year it is wrong
again.

This module measures exactly that gap, with three schemes:

``random``      the standard split (what the main report uses)
``station``     leave-station-out (GroupKFold on location_name): a *new place*
``state``       leave-state-out: a *new region*
``temporal``    train on early years, test on later years: a *new time*

The difference between ``random`` and ``station``/``temporal`` is the optimism
that a random split hides. It is the single most important number to quote when
someone asks "will this work in another district?".
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import CATEGORICAL_FEATURES, NUMERIC_FEATURES, RANDOM_STATE, TARGET, TEST_SIZE
from .evaluate import classification_metrics
from .features import make_feature_pipeline
from .real_data import spatial_group_splits, temporal_split

# Three representative learners: one linear, two ensembles. Enough to show the
# effect without re-running the full seven-model grid on every fold.
DEFAULT_MODELS = {
    "Logistic Regression": {"scale": True, "params": {}},
    "Random Forest": {"scale": False, "params": {}},
    "XGBoost": {"scale": False, "params": {}},
}

SCHEME_LABELS = {
    "random": "Random 80/20 (standard, optimistic)",
    "station": "Leave-station-out (new location)",
    "state": "Leave-state-out (new region)",
    "temporal": "Train past / test future (new time)",
}


def _build_model(name: str, scale: bool, seed: int):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.linear_model import LogisticRegression

    pipe = make_feature_pipeline(scale=scale)
    if name == "Logistic Regression":
        clf = LogisticRegression(max_iter=3000, class_weight="balanced", random_state=seed)
    elif name == "Random Forest":
        clf = RandomForestClassifier(n_estimators=250, min_samples_leaf=2,
                                     class_weight="balanced_subsample",
                                     n_jobs=-1, random_state=seed)
    elif name == "XGBoost":
        try:
            from xgboost import XGBClassifier
        except Exception:                      # pragma: no cover
            return None
        clf = XGBClassifier(n_estimators=300, learning_rate=0.08, max_depth=4,
                            subsample=0.9, colsample_bytree=0.9, reg_lambda=1.0,
                            tree_method="hist", eval_metric="logloss",
                            n_jobs=-1, random_state=seed)
    else:                                      # pragma: no cover
        raise ValueError(f"unknown model {name}")
    pipe.steps.append(("clf", clf))
    return pipe


def _fit_score(pipe, X_train, y_train, X_test, y_test) -> dict:
    pipe.fit(X_train, y_train)
    prob = pipe.predict_proba(X_test)[:, 1]
    return classification_metrics(y_test, prob, threshold=0.5)


def run_scheme(df: pd.DataFrame, scheme: str, model_names: list[str] | None = None,
               seed: int = RANDOM_STATE, cutoff_year: int | None = None,
               n_splits: int = 5, verbose: bool = True) -> pd.DataFrame:
    """Evaluate every model under one validation scheme.

    Returns one row per (scheme, model, fold) with the metrics at threshold 0.5, so
    the comparison is threshold-free between schemes (the tuned threshold is a
    separate policy decision, applied in the main training run).
    """
    model_names = model_names or list(DEFAULT_MODELS)
    X = df.drop(columns=[TARGET])
    y = df[TARGET].astype(int)
    rows: list[dict] = []

    if scheme == "random":
        from sklearn.model_selection import train_test_split
        tr, te = train_test_split(np.arange(len(df)), test_size=TEST_SIZE,
                                  stratify=y, random_state=seed)
        folds = [(tr, te)]
    elif scheme in {"station", "state"}:
        group_col = "location_name" if scheme == "station" else "state"
        if group_col not in df.columns:
            raise ValueError(f"{group_col} column required for scheme '{scheme}'")
        folds = spatial_group_splits(df[group_col], n_splits=n_splits)
    elif scheme == "temporal":
        if "observation_date" not in df.columns:
            raise ValueError("observation_date column required for the temporal scheme")
        cutoff = cutoff_year if cutoff_year is not None else int(
            pd.to_datetime(df["observation_date"]).dt.year.quantile(0.7))
        tr, te = temporal_split(df["observation_date"], cutoff)
        if len(te) == 0 or len(tr) == 0:
            raise ValueError(f"temporal split at {cutoff} produced an empty side")
        folds = [(tr, te)]
        scheme = f"temporal (<= {cutoff} -> > {cutoff})"
    else:                                       # pragma: no cover
        raise ValueError(f"unknown scheme {scheme}")

    for name in model_names:
        spec = DEFAULT_MODELS.get(name, {"scale": True})
        pipe = _build_model(name, spec["scale"], seed)
        if pipe is None:
            if verbose:
                print(f"  [skip] {name} unavailable")
            continue
        for fold_i, (tr, te) in enumerate(folds):
            X_tr = X.iloc[tr] if hasattr(tr, "__len__") else X.loc[tr]
            X_te = X.iloc[te] if hasattr(te, "__len__") else X.loc[te]
            m = _fit_score(pipe, X_tr, y.iloc[tr], X_te, y.iloc[te])
            groups_in_test = (df.iloc[te]["location_name"].nunique()
                              if "location_name" in df.columns else np.nan)
            rows.append({
                "scheme": scheme,
                "model": name,
                "fold": fold_i,
                "n_test": m["n"],
                "positives": m["positives"],
                "test_locations": groups_in_test,
                "accuracy": m["accuracy"],
                "recall": m["recall"],
                "precision": m["precision"],
                "f1": m["f1"],
                "roc_auc": m["roc_auc"],
                "false_negative_rate": m["false_negative_rate"],
            })
        if verbose:
            sub = pd.DataFrame([r for r in rows if r["model"] == name])
            print(f"  {name:<20} recall {sub['recall'].mean():.3f}  "
                  f"F1 {sub['f1'].mean():.3f}  AUC {sub['roc_auc'].mean():.3f}")
    return pd.DataFrame(rows)


def run_generalization_study(df: pd.DataFrame, model_names: list[str] | None = None,
                             cutoff_year: int | None = None,
                             save_path=None, verbose: bool = True) -> pd.DataFrame:
    """Run all four schemes and return the raw per-fold results."""
    frames = []
    for scheme in ["random", "station", "state", "temporal"]:
        if verbose:
            print(f"\n=== scheme: {scheme} ===")
        try:
            frames.append(run_scheme(df, scheme, model_names, cutoff_year=cutoff_year,
                                     verbose=verbose))
        except Exception as exc:               # keep the study alive if one scheme fails
            if verbose:
                print(f"  [skipped] {scheme}: {exc}")
    out = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if save_path and not out.empty:
        out.to_csv(save_path, index=False)
    return out


def summarize(results: pd.DataFrame) -> pd.DataFrame:
    """Mean and spread per (scheme, model), plus the optimism gap vs random."""
    if results.empty:
        return results
    agg = (results.groupby(["scheme", "model"])
           .agg(recall=("recall", "mean"), recall_std=("recall", "std"),
                precision=("precision", "mean"), f1=("f1", "mean"),
                roc_auc=("roc_auc", "mean"), roc_auc_std=("roc_auc", "std"),
                false_negative_rate=("false_negative_rate", "mean"),
                folds=("fold", "nunique"), n_test=("n_test", "sum"))
           .reset_index())
    base = agg[agg["scheme"] == "random"].set_index("model")
    agg["auc_gap_vs_random"] = agg.apply(
        lambda r: (base.loc[r["model"], "roc_auc"] - r["roc_auc"]
                   if r["model"] in base.index else np.nan), axis=1)
    agg["recall_gap_vs_random"] = agg.apply(
        lambda r: (base.loc[r["model"], "recall"] - r["recall"]
                   if r["model"] in base.index else np.nan), axis=1)
    return agg.round(4)


def plot_generalization(summary: pd.DataFrame, path=None) -> str | None:
    """Bar chart: AUC / recall per scheme, averaging over models."""
    if summary.empty:
        return None
    import matplotlib.pyplot as plt

    from .config import FIGURES_DIR
    from .style import PALETTE, save

    scheme_order = [s for s in summary["scheme"].unique()]
    means = (summary.groupby("scheme")[["roc_auc", "recall", "f1"]].mean()
             .reindex(scheme_order))
    fig, ax = plt.subplots(figsize=(9.5, 4.4))
    means.plot(kind="bar", ax=ax, width=0.78,
               color=[PALETTE["no_flood"], PALETTE["flood"], PALETTE["accent"]])
    ax.set_ylim(0, 1.05)
    ax.set_xlabel("")
    ax.set_ylabel("score (mean over models)")
    ax.set_title("Generalisation under random vs spatial vs temporal validation")
    ax.legend(ncol=3, fontsize=8, loc="lower left")
    ax.tick_params(axis="x", rotation=12)
    for c in ax.containers:
        ax.bar_label(c, fmt="%.3f", fontsize=7, padding=2)
    return save(fig, path or FIGURES_DIR / "21_generalization_validation.png")

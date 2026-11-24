"""Explainability: global feature importance, permutation importance, SHAP.

Three levels of "why did the model say that?"
---------------------------------------------
1. **Impurity / coefficient importance** -- cheap, computed from the fitted model.
   Biased towards high-cardinality features, so never the whole story.
2. **Permutation importance** -- shuffle one feature and measure the drop in
   ROC-AUC on held-out data. Model-agnostic, measures *predictive* usefulness.
3. **SHAP** -- game-theoretic attribution, exact for tree ensembles via
   TreeExplainer. Gives per-row contributions and a global ranking that is
   consistent with the model's own behaviour.

All three are reported, because they disagree in informative ways.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.inspection import permutation_importance
from sklearn.pipeline import Pipeline

from .config import CATEGORICAL_FEATURES, FIGURES_DIR, NUMERIC_FEATURES
from .style import PALETTE, save

try:
    import shap
    HAS_SHAP = True
except Exception:                        # pragma: no cover
    HAS_SHAP = False


def _final_estimator(pipeline: Pipeline):
    return pipeline.steps[-1][1] if hasattr(pipeline, "steps") else pipeline


def _transformer(pipeline: Pipeline) -> Pipeline:
    return Pipeline(pipeline.steps[:-1])


def transformed_feature_names(pipeline: Pipeline) -> list[str]:
    return list(_transformer(pipeline).get_feature_names_out())


def feature_importance_table(pipeline: Pipeline) -> pd.DataFrame:
    """Native importance: tree impurity decrease or standardised |coefficient|."""
    clf = _final_estimator(pipeline)
    names = transformed_feature_names(pipeline)
    if hasattr(clf, "feature_importances_"):
        values, kind = clf.feature_importances_, "impurity (tree)"
    elif hasattr(clf, "coef_"):
        values, kind = np.abs(np.ravel(clf.coef_)), "|coefficient|"
    else:
        return pd.DataFrame(columns=["feature", "importance", "kind"])
    if len(values) != len(names):
        return pd.DataFrame(columns=["feature", "importance", "kind"])
    total = values.sum() or 1.0
    return (pd.DataFrame({"feature": names, "importance": values / total, "kind": kind})
            .sort_values("importance", ascending=False).reset_index(drop=True))


def plot_feature_importance(table: pd.DataFrame, title: str, path=None,
                            top_n: int = 15) -> str:
    top = table.head(top_n).iloc[::-1]
    fig, ax = plt.subplots(figsize=(7.6, 0.32 * len(top) + 1.6))
    colors = [PALETTE["flood"] if i >= len(top) - 3 else PALETTE["no_flood"]
              for i in range(len(top))]
    ax.barh(top["feature"], top["importance"], color=colors)
    ax.set_xlabel("relative importance")
    ax.set_title(title)
    ax.tick_params(axis="y", labelsize=8)
    return save(fig, path or FIGURES_DIR / "16_feature_importance.png")


def permutation_table(pipeline: Pipeline, X: pd.DataFrame, y, n_repeats: int = 5,
                      sample: int = 4000, seed: int = 42) -> pd.DataFrame:
    """Permutation importance on (a sample of) the held-out data, in AUC units.

    Only the modelled columns are shuffled. Permuting an identifier or a date
    column is meaningless (it cannot change the prediction, because the pipeline
    drops it), and would crowd the table with zeros.
    """
    modelled = [c for c in (NUMERIC_FEATURES + CATEGORICAL_FEATURES) if c in X.columns]
    if modelled:
        X = X[modelled]
    if len(X) > sample:
        X = X.sample(sample, random_state=seed)
        y = y.loc[X.index]
    result = permutation_importance(pipeline, X, y, scoring="roc_auc",
                                    n_repeats=n_repeats, random_state=seed, n_jobs=-1)
    return (pd.DataFrame({"feature": X.columns,
                          "importance_mean": result.importances_mean,
                          "importance_std": result.importances_std})
            .sort_values("importance_mean", ascending=False).reset_index(drop=True))


def plot_permutation(table: pd.DataFrame, path=None, top_n: int = 12) -> str:
    top = table.head(top_n).iloc[::-1]
    fig, ax = plt.subplots(figsize=(7.6, 0.34 * len(top) + 1.5))
    ax.barh(top["feature"], top["importance_mean"], xerr=top["importance_std"],
            color=PALETTE["accent"], error_kw={"lw": 0.8, "capsize": 2})
    ax.axvline(0, color="k", lw=0.8)
    ax.set_xlabel("drop in ROC-AUC when the feature is shuffled")
    ax.set_title("Permutation importance (model-agnostic)")
    ax.tick_params(axis="y", labelsize=8)
    return save(fig, path or FIGURES_DIR / "17_permutation_importance.png")


def shap_summary(pipeline: Pipeline, X: pd.DataFrame, path=None,
                 max_rows: int = 400, seed: int = 42) -> dict | None:
    """SHAP beeswarm for *any* model in the comparison.

    Tree ensembles use the exact ``TreeExplainer``. Anything else (SVM, KNN,
    logistic regression) uses ``PermutationExplainer``, which is model-agnostic
    and bounded in cost: it evaluates ``2*F+1`` coalition masks per row instead
    of all ``2^F`` subsets. That keeps SHAP usable for the SVM that won here
    rather than silently skipping the explainability deliverable.
    """
    if not HAS_SHAP:
        return None
    clf = _final_estimator(pipeline)
    if len(X) > max_rows:
        X = X.sample(max_rows, random_state=seed)

    names = transformed_feature_names(pipeline)
    Xt = _transformer(pipeline).transform(X)
    Xt = np.asarray(Xt.toarray() if hasattr(Xt, "toarray") else Xt, dtype=float)

    is_tree = hasattr(clf, "feature_importances_")
    Xt_plot = Xt
    try:
        if is_tree:
            values = shap.TreeExplainer(clf).shap_values(Xt)
            method = "TreeExplainer (exact)"
        else:
            # PermutationExplainer costs O(rows x evals x background). Keep it
            # bounded so training stays under a minute even for an SVM winner.
            def predict_positive(matrix):
                return clf.predict_proba(matrix)[:, 1]

            Xt_plot = Xt[: min(120, len(Xt))]
            background = Xt[: min(30, len(Xt))]
            explainer = shap.PermutationExplainer(predict_positive, background,
                                                  seed=seed)
            values = explainer(Xt_plot, max_evals=Xt.shape[1] + 1).values
            method = "PermutationExplainer (model-agnostic)"
    except Exception as exc:              # pragma: no cover - backend quirks
        print(f"  [shap] skipped: {exc}")
        return None

    if isinstance(values, list):          # older API: [class0, class1]
        values = values[1]
    values = np.asarray(values, dtype=float)
    if values.ndim == 3:                  # (rows, features, classes)
        values = values[:, :, -1]

    fig = plt.figure(figsize=(8.6, 6))
    shap.summary_plot(values, Xt_plot, feature_names=names, show=False,
                      max_display=14, plot_size=(8.6, 6))
    target = path or FIGURES_DIR / "18_shap_summary.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    plt.gcf().savefig(target, bbox_inches="tight")
    plt.close("all")

    mean_abs = np.abs(values).mean(axis=0)
    table = (pd.DataFrame({"feature": names, "mean_abs_shap": mean_abs})
             .sort_values("mean_abs_shap", ascending=False).reset_index(drop=True))
    return {"figure": str(target), "table": table, "method": method}


def save_importance_bundle(pipeline: Pipeline, X: pd.DataFrame, y,
                          out_csv, figures: bool = True,
                          with_shap: bool = True) -> dict:
    """Run all three explainers and persist the tables.

    ``primary`` is the ranking used in the report and the dashboard: the model's
    own importance when it has one, otherwise permutation importance (so a
    non-tree winner still gets an honest global ranking instead of an empty
    panel).
    """
    native = feature_importance_table(pipeline)
    perm = permutation_table(pipeline, X, y)
    shap_out = shap_summary(pipeline, X) if with_shap else None

    if figures and not native.empty:
        plot_feature_importance(native, "Native feature importance")
    if figures:
        plot_permutation(perm)

    frames = []
    if not native.empty:
        frames.append(native.rename(columns={"importance": "score"})
                      .assign(method=native["kind"]))
    frames.append(perm.rename(columns={"importance_mean": "score"})
                  .assign(method="permutation (AUC drop)"))
    pd.concat(frames, ignore_index=True).to_csv(out_csv, index=False)
    if shap_out is not None:
        shap_out["table"].to_csv(str(out_csv).replace(".csv", "_shap.csv"), index=False)

    primary = native.rename(columns={"importance": "importance"}) \
        if not native.empty else \
        perm.rename(columns={"importance_mean": "importance"})[
            ["feature", "importance"]].assign(kind="permutation (AUC drop)")
    return {"native": native, "permutation": perm, "shap": shap_out,
            "primary": primary}

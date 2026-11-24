"""Model training: cross-validation, hyper-parameter tuning, threshold selection.

The four experiments that answer "is this model any good?"
----------------------------------------------------------
1. Train/test split (80/20, stratified) -> an untouched hold-out set.
2. 5-fold StratifiedKFold on the training half -> a stable performance estimate
   with error bars, instead of one lucky split.
3. GridSearchCV inside each fold -> hyper-parameters are tuned *without* touching
   the test set (that is what stops optimistic results).
4. Out-of-fold probabilities on the training half -> choose the decision
   threshold without ever looking at the test set.

Why tune the threshold at all? The default 0.5 maximises neither recall nor
business value. For a warning system we deliberately lower the cut-off until we
catch the desired share of floods, accepting more false alarms.
"""
from __future__ import annotations

import json
import time
from datetime import datetime

import joblib

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import (
    GridSearchCV,
    StratifiedKFold,
    cross_val_predict,
    train_test_split,
)
from sklearn.neighbors import KNeighborsClassifier
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

from .config import (
    CATEGORICAL_FEATURES,
    CLEAN_DATASET_PATH,
    FIGURES_DIR,
    COMPARISON_PATH,
    CV_FOLDS,
    CV_RESULTS_PATH,
    F_BETA_FOR_THRESHOLD,
    METRICS_PATH,
    MODEL_BUNDLE_PATH,
    MODELS_DIR,
    NUMERIC_FEATURES,
    RANDOM_STATE,
    TARGET,
    TARGET_RECALL,
    TEST_SIZE,
)
from .evaluate import (
    METRIC_COLUMNS,
    best_threshold_fbeta,
    classification_metrics,
    false_negative_analysis,
    lead_time_table,
    location_risk_table,
    plot_confusion_matrix,
    plot_lead_time,
    plot_model_comparison,
    plot_pr_curves,
    plot_roc_curves,
    plot_threshold_analysis,
    threshold_for_recall,
)
from .features import make_feature_pipeline
from .preprocessing import load_and_clean

# Raw inputs the caller must supply at inference time (stored in the bundle).
MODEL_BUNDLE_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES

try:                                    # XGBoost is optional but recommended
    from xgboost import XGBClassifier
    HAS_XGBOOST = True
except Exception:                       # pragma: no cover
    HAS_XGBOOST = False


# --------------------------------------------------------------------------- #
# Candidate algorithms
# --------------------------------------------------------------------------- #
def model_specs() -> dict:
    """name -> (estimator, param grid, needs_scaling, why this algorithm)."""
    specs = {
        "Logistic Regression": (
            LogisticRegression(max_iter=3000, class_weight="balanced",
                               random_state=RANDOM_STATE),
            {"clf__C": [0.1, 1.0, 10.0]},
            True,
            "Linear baseline: every feature pushes the log-odds up or down by a "
            "constant amount. Fast, interpretable, hard to beat on small tabular data.",
        ),
        "Decision Tree": (
            DecisionTreeClassifier(class_weight="balanced", random_state=RANDOM_STATE),
            {"clf__max_depth": [4, 8, None], "clf__min_samples_leaf": [5, 25]},
            False,
            "Axis-aligned splits = human-readable 'if rainfall > x AND slope > y' rules. "
            "High variance: a single tree overfits easily, which we demonstrate.",
        ),
        "Random Forest": (
            RandomForestClassifier(n_estimators=300, class_weight="balanced_subsample",
                                   n_jobs=-1, random_state=RANDOM_STATE),
            {"clf__max_depth": [None, 12], "clf__min_samples_leaf": [1, 4]},
            False,
            "Bagging many decorrelated trees cuts variance and gives stable feature "
            "importances. A strong, low-maintenance default for tabular hazard data.",
        ),
        "SVM (RBF)": (
            SVC(kernel="rbf", probability=True, class_weight="balanced",
                random_state=RANDOM_STATE),
            {"clf__C": [1.0, 10.0], "clf__gamma": ["scale"]},
            True,
            "Finds a maximum-margin boundary; the RBF kernel captures non-linear "
            "interactions. Sensitive to feature scale, hence standardisation.",
        ),
        "K-Nearest Neighbors": (
            KNeighborsClassifier(n_jobs=-1),
            {"clf__n_neighbors": [9, 21], "clf__weights": ["distance"]},
            True,
            "Non-parametric 'similar catchments flood similarly'. No training cost, "
            "but slow at prediction time and hurt by irrelevant features.",
        ),
        "Gradient Boosting": (
            GradientBoostingClassifier(random_state=RANDOM_STATE),
            {"clf__n_estimators": [200, 350], "clf__learning_rate": [0.05, 0.1],
             "clf__max_depth": [3]},
            False,
            "Sequential boosting: each tree fits the previous ensemble's residual, so "
            "it usually beats a random forest on tabular data.",
        ),
    }
    if HAS_XGBOOST:
        specs["XGBoost"] = (
            XGBClassifier(
                n_estimators=350, learning_rate=0.08, max_depth=4,
                subsample=0.9, colsample_bytree=0.9, reg_lambda=1.0,
                tree_method="hist", eval_metric="logloss",
                n_jobs=-1, random_state=RANDOM_STATE,
            ),
            {"clf__max_depth": [3, 5], "clf__n_estimators": [250, 400]},
            False,
            "Regularised gradient boosting (L1/L2 + row/column subsampling). Usually "
            "the accuracy leader on tabular problems; still a black box, so we explain it.",
        )
    return specs


# --------------------------------------------------------------------------- #
# Training
# --------------------------------------------------------------------------- #
def train_all(df: pd.DataFrame | None = None, verbose: bool = True) -> dict:
    """Run the full experiment and persist every artefact."""
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    if df is None:
        df = load_and_clean(CLEAN_DATASET_PATH if CLEAN_DATASET_PATH.exists()
                            else None, verbose=verbose)

    X = df.drop(columns=[TARGET])
    y = df[TARGET].astype(int)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, stratify=y, random_state=RANDOM_STATE)

    cv = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)
    scoring = {"accuracy": "accuracy", "precision": "precision", "recall": "recall",
               "f1": "f1", "roc_auc": "roc_auc"}

    specs = model_specs()
    test_metrics: dict[str, dict] = {}
    cv_summary: dict[str, dict] = {}
    cv_rows: list[pd.DataFrame] = []
    prob_map: dict[str, np.ndarray] = {}
    fitted: dict[str, object] = {}
    oof_map: dict[str, np.ndarray] = {}
    thresholds: dict[str, dict] = {}
    timings: dict[str, float] = {}

    for name, (estimator, grid, needs_scale, _why) in specs.items():
        t0 = time.time()
        if verbose:
            print(f"\n=== {name} ===")
        pipe = make_feature_pipeline(scale=needs_scale)
        pipe.steps.append(("clf", estimator))

        search = GridSearchCV(pipe, grid, scoring=scoring, refit="roc_auc",
                              cv=cv, n_jobs=-1, return_train_score=True)
        search.fit(X_train, y_train)
        best = search.best_estimator_
        fitted[name] = best

        # --- 5-fold CV summary of the tuned model -------------------------
        idx = search.best_index_
        cv_summary[name] = {
            m: float(search.cv_results_[f"mean_test_{m}"][idx]) for m in scoring
        }
        cv_summary[name]["fit_seconds"] = round(time.time() - t0, 1)
        cv_summary[name]["best_params"] = {k: _jsonable(v)
                                           for k, v in search.best_params_.items()}

        res = pd.DataFrame(search.cv_results_)
        res["model"] = name
        keep = ["model", "params", "mean_test_recall", "mean_test_precision",
                "mean_test_f1", "mean_test_roc_auc", "mean_train_recall",
                "mean_train_roc_auc", "rank_test_roc_auc", "std_test_roc_auc"]
        cv_rows.append(res[[c for c in keep if c in res.columns]])

        # --- out-of-fold probabilities (threshold tuning, no test leakage) --
        oof = cross_val_predict(best, X_train, y_train, cv=cv,
                                method="predict_proba", n_jobs=-1)[:, 1]
        oof_map[name] = oof
        t_fb2, f2 = best_threshold_fbeta(y_train, oof, beta=F_BETA_FOR_THRESHOLD)
        t_rec = threshold_for_recall(y_train, oof, TARGET_RECALL)
        thresholds[name] = {"fbeta2": round(t_fb2, 2), "fbeta2_score": round(f2, 3),
                            "target_recall": round(t_rec, 2), "target": TARGET_RECALL}

        # --- hold-out evaluation ------------------------------------------
        prob = best.predict_proba(X_test)[:, 1]
        prob_map[name] = prob
        m = classification_metrics(y_test, prob, threshold=t_fb2)
        m["threshold_default"] = 0.5
        m["recall_at_0.5"] = classification_metrics(y_test, prob, 0.5)["recall"]
        m["f1_at_0.5"] = classification_metrics(y_test, prob, 0.5)["f1"]
        m["cv_roc_auc"] = cv_summary[name]["roc_auc"]
        m["cv_recall"] = cv_summary[name]["recall"]
        m["train_seconds"] = round(time.time() - t0, 1)
        m["best_params"] = cv_summary[name]["best_params"]
        # Persist every candidate, not only the eventual winner, so the whole
        # comparison can be re-scored without re-running the grid search.
        cand_dir = MODELS_DIR / "candidates"
        cand_dir.mkdir(parents=True, exist_ok=True)
        joblib.dump({
            "pipeline": best,
            "model_name": name,
            "threshold": float(t_fb2),
            "best_params": {k: _jsonable(v) for k, v in search.best_params_.items()},
            "trained_at": datetime.now().isoformat(timespec="seconds"),
            "data_source": str(df.get("data_source", pd.Series(["unknown"])).iloc[0]),
            "is_synthetic": int(df.get("is_synthetic", pd.Series([0])).max()),
        }, cand_dir / f"{_slug(name)}.joblib")

        test_metrics[name] = m
        timings[name] = m["train_seconds"]
        if verbose:
            print(f"  best params : {cv_summary[name]['best_params']}")
            print(f"  CV ROC-AUC  : {m['cv_roc_auc']:.4f} | CV recall: {m['cv_recall']:.4f}")
            print(f"  test recall : {m['recall']:.4f} | precision {m['precision']:.4f} "
                  f"| F1 {m['f1']:.4f} | AUC {m['roc_auc']:.4f}")
            print(f"  threshold   : {t_fb2:.2f} (F2-optimal) | FN {m['fn']} of {m['positives']}")

    # ------------------------------------------------------------------ #
    # Model selection: recall-weighted composite (documented, not hidden)
    # ------------------------------------------------------------------ #
    def composite(m: dict) -> float:
        return 0.40 * m["recall"] + 0.25 * m["f1"] + 0.25 * m["roc_auc"] + 0.10 * m["precision"]

    ranking = sorted(test_metrics, key=lambda n: composite(test_metrics[n]), reverse=True)
    best_name = ranking[0]
    best_pipe = fitted[best_name]
    best_threshold = thresholds[best_name]["fbeta2"]
    best_prob = prob_map[best_name]

    # ------------------------------------------------------------------ #
    # Comparison table
    # ------------------------------------------------------------------ #
    comparison = pd.DataFrame([
        {"model": name,
         "accuracy": m["accuracy"], "precision": m["precision"], "recall": m["recall"],
         "f1": m["f1"], "roc_auc": m["roc_auc"], "pr_auc": m["pr_auc"],
         "false_negative_rate": m["false_negative_rate"],
         "fn": m["fn"], "fp": m["fp"], "tp": m["tp"], "tn": m["tn"],
         "threshold": m["threshold"], "cv_roc_auc": m["cv_roc_auc"],
         "composite_score": composite(m),
         "train_seconds": m["train_seconds"]}
        for name, m in test_metrics.items()
    ]).sort_values("composite_score", ascending=False).reset_index(drop=True)
    comparison.insert(0, "rank", np.arange(1, len(comparison) + 1))
    comparison.round(4).to_csv(COMPARISON_PATH, index=False)

    # ------------------------------------------------------------------ #
    # Analyses on the winner
    # ------------------------------------------------------------------ #
    lead = lead_time_table(df.loc[X_test.index], best_prob, best_threshold)
    fn = false_negative_analysis(df.loc[X_test.index], best_prob, best_threshold)
    loc = location_risk_table(df.loc[X_test.index], best_prob, best_threshold)

    # --- explainability (native + permutation + SHAP) -------------------
    importance_payload: list[dict] = []
    permutation_payload: list[dict] = []
    shap_payload: list[dict] = []
    shap_method = "unavailable"
    try:
        from .explain import save_importance_bundle
        # SHAP is deliberately *not* run inline: PermutationExplainer on a
        # non-tree winner costs minutes. `scripts/make_shap.py` computes it
        # against the saved model in a bounded, separate step.
        importance = save_importance_bundle(
            best_pipe, X_test, y_test, MODELS_DIR / "feature_importance.csv",
            with_shap=False)
        primary = importance["primary"]
        if not primary.empty:
            importance_payload = primary.head(15).round(5).to_dict("records")
        permutation_payload = (importance["permutation"].head(15)
                               .round(5).to_dict("records"))
        if importance["shap"] is not None:
            shap_payload = (importance["shap"]["table"].head(15)
                            .round(6).to_dict("records"))
            shap_method = importance["shap"]["method"]
        if verbose:
            print("  explainability: importance ranking saved"
                  f" ({primary['kind'].iloc[0] if not primary.empty else 'none'})"
                  f"{'; SHAP: ' + shap_method if shap_method != 'unavailable' else ''}")
    except Exception as exc:              # never let an expl. failure kill training
        if verbose:
            print(f"  [explain] skipped: {exc}")

    plot_roc_curves(y_test, prob_map)
    plot_pr_curves(y_test, prob_map)
    plot_model_comparison(comparison)
    plot_confusion_matrix(y_test, best_prob, best_threshold,
                          f"{best_name} (test set)")
    plot_threshold_analysis(y_test, best_prob, best_threshold)
    plot_lead_time(lead)
    fn["by_location"].to_csv(MODELS_DIR / "false_negatives_by_location.csv", index=False)
    fn["worst_cases"].to_csv(MODELS_DIR / "false_negatives_worst_cases.csv", index=False)
    fn["profile"].to_csv(MODELS_DIR / "false_negative_profile.csv", index=False)
    lead.to_csv(MODELS_DIR / "lead_time_metrics.csv", index=False)
    loc.to_csv(MODELS_DIR / "location_risk.csv", index=False)
    pd.concat(cv_rows, ignore_index=True).to_csv(CV_RESULTS_PATH, index=False)

    # ------------------------------------------------------------------ #
    # Persist the winner + everything the dashboard needs
    # ------------------------------------------------------------------ #
    bundle = {
        "pipeline": best_pipe,
        "model_name": best_name,
        "threshold": float(best_threshold),
        "threshold_target_recall": float(thresholds[best_name]["target_recall"]),
        "trained_at": datetime.now().isoformat(timespec="seconds"),
        "sklearn_version": __import__("sklearn").__version__,
        "data_source": str(df.get("data_source", pd.Series(["unknown"])).iloc[0]),
        "is_synthetic": int(df.get("is_synthetic", pd.Series([0])).max()),
        "feature_columns": list(MODEL_BUNDLE_FEATURES),
        "random_state": RANDOM_STATE,
    }
    joblib.dump(bundle, MODEL_BUNDLE_PATH)

    metrics_payload = {
        "generated_at": bundle["trained_at"],
        "dataset": {
            "source": bundle["data_source"],
            "is_synthetic": bool(bundle["is_synthetic"]),
            "rows_total": int(len(df)),
            "rows_train": int(len(X_train)),
            "rows_test": int(len(X_test)),
            "positive_rate": round(float(y.mean()), 4),
            "n_features_modelled": len(MODEL_BUNDLE_FEATURES) + 1,
            "locations": int(df["location_name"].nunique()),
        },
        "experiment": {
            "test_size": TEST_SIZE, "cv_folds": CV_FOLDS,
            "random_state": RANDOM_STATE,
            "selection_rule": "composite = 0.40*recall + 0.25*F1 + 0.25*ROC-AUC + 0.10*precision",
            "threshold_rule": f"maximise F{F_BETA_FOR_THRESHOLD:.0f} on out-of-fold train predictions",
            "target_recall": TARGET_RECALL,
            "xgboost_available": HAS_XGBOOST,
        },
        "best_model": best_name,
        "decision_threshold": float(best_threshold),
        "thresholds": thresholds,
        "cv": cv_summary,
        "test": test_metrics,
        "comparison": comparison.round(4).to_dict(orient="records"),
        "lead_time": lead.round(4).to_dict(orient="records"),
        "feature_importance": importance_payload,
        "feature_importance_method": (importance_payload[0].get("kind")
                                      if importance_payload else "unavailable"),
        "permutation_importance": permutation_payload,
        "shap_importance": shap_payload,
        "shap_method": shap_method,
        "false_negative": {
            "count": fn["count"],
            "rate": round(fn["false_negative_rate"], 4),
            "profile": fn["profile"].to_dict(orient="records"),
            "by_location": fn["by_location"].to_dict(orient="records"),
        },

        "test_positives": int(y_test.sum()),
        "test_negatives": int((1 - y_test).sum()),
    }
    METRICS_PATH.write_text(json.dumps(metrics_payload, indent=2, default=_jsonable))
    if verbose:
        print(f"\n>>> Best model: {best_name} (threshold {best_threshold:.2f})")
        print(f">>> Artefacts written to {MODELS_DIR}")
        print(comparison[["rank", "model", "recall", "precision", "f1",
                          "roc_auc", "false_negative_rate"]].to_string(index=False))
    return {"metrics": metrics_payload, "comparison": comparison,
            "bundle_path": str(MODEL_BUNDLE_PATH), "fn": fn, "lead": lead, "loc": loc}


def _slug(name: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in name.lower()).strip("_")


def _jsonable(value):
    """numpy / sklearn objects -> JSON-safe python types."""
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if value is None:
        return None
    return value


if __name__ == "__main__":
    train_all()

"""Generate notebooks/01_flood_risk_experiments.ipynb.

The notebook is deliberately *thin*: it calls the same package functions the CLI
scripts use, so there is exactly one implementation of every method. Cells are
ordered as a teaching narrative -- concept, then code, then interpretation.

    python scripts/build_notebook.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notebooks" / "01_flood_risk_experiments.ipynb"


def md(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {},
            "source": text.strip("\n").splitlines(keepends=True)}


def code(text: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {},
            "outputs": [], "source": text.strip("\n").splitlines(keepends=True)}


CELLS = [
    md("""
# Flash-Flood Risk Prediction for Hilly Terrain
### A supervised binary-classification study  ·  SIH 2026 (SIH26192)

This notebook is the **experiment log** for the project. It walks through the same
steps as the production scripts, in the order a viva examiner will ask about them:

1. Problem formulation and the label definition
2. Loading and inspecting the data
3. Cleaning, missing values, encoding
4. Exploratory data analysis
5. Feature engineering
6. Train/test split and cross-validation
7. Overfitting and underfitting (a hands-on experiment)
8. Threshold selection: why 0.5 is wrong for flood warning
9. Model comparison and error analysis
10. Lead-time evaluation and location-wise risk
11. Explainability (feature importance, permutation, SHAP)
12. Inference on a new observation

> **Data caveat.** If `is_synthetic == 1` the dataset is *simulated* by a
> physics-informed generator. The notebook then demonstrates the **method**; the
> numbers are not evidence of real forecast skill. See `docs/PROVENANCE.md`.
"""),

    md("""
## 0. Setup
`sys.path` is extended so the notebook can import the `floodrisk` package from
`src/`. Run the CLI commands first if the artefacts are missing.
"""),
    code("""
import sys, json
from pathlib import Path

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from floodrisk.config import (CLEAN_DATASET_PATH, METRICS_PATH, TARGET,
                              NUMERIC_FEATURES, CATEGORICAL_FEATURES)
from floodrisk.preprocessing import load_and_clean
from floodrisk.features import add_engineered_features
from floodrisk import eda

pd.set_option("display.width", 120)
pd.set_option("display.max_columns", 40)
print("ROOT:", ROOT)
print("clean dataset exists:", CLEAN_DATASET_PATH.exists())
print("trained metrics exist:", METRICS_PATH.exists())
"""),

    md("""
## 1. Problem formulation

**Task.** Binary classification. For a (location, issue time, time window) triple decide:

- `1` — a flash flood is observed at that location within the window
- `0` — no flash flood in the window

**Why classification and not regression?** The deliverable is a *decision*
(alert / no alert). A regression would predict a continuous peak discharge; that
is useful, but it needs stream-gauge data we do not have, and it does not answer
the operational question. Classification also lets us tune the error trade-off
directly: a false negative (missed flood) is far worse than a false positive.

**Why supervised?** Every training row has a known outcome, so the model learns
the mapping from measured conditions to the label. Unsupervised clustering would
find "wet" and "dry" groups but could not tell us which group floods.
"""),

    md("""
## 2. Load and inspect

`load_and_clean` standardises headers, fixes land-cover spellings, converts
impossible sensor values to NaN, removes duplicates and derives `month`/`year`.
It deliberately **leaves NaN in place**: the imputer is fitted inside the model
pipeline on training folds only, which prevents test-set leakage.
"""),
    code("""
df = load_and_clean(CLEAN_DATASET_PATH)
print("shape:", df.shape)
df.head()
"""),
    code("""
df[[*NUMERIC_FEATURES, TARGET]].describe().T.round(2)
"""),
    code("""
summary = eda.basic_summary(df)
for k, v in summary.items():
    print(f"{k:<18}: {v}")
"""),

    md("""
## 3. Cleaning and missing values

| Problem | Detection | Action |
|---|---|---|
| Impossible value (soil moisture 130 %, river distance -40 m) | physical bounds in `config.PHYSICAL_BOUNDS` | set to NaN (it is not a measurement) |
| Missing sensor reading | `NaN` | impute **inside** the pipeline with the training median |
| Inconsistent category | alias table | map to one of six canonical classes |
| Duplicate export | `drop_duplicates` | drop |

Why median and not mean? The distributions are right-skewed (rainfall!), so the
median is robust to extremes. Why not drop rows? 1-3.5 % missing per column across
six columns would throw away roughly a fifth of the data.
"""),
    code("""
miss = df.isna().sum().sort_values(ascending=False)
miss[miss > 0].to_frame("missing").assign(pct=lambda d: (d["missing"]/len(df)*100).round(2))
"""),
    code("""
print("canonical land-cover classes:", sorted(df["land_cover"].unique()))
print("\\nland-cover share (%):")
print((df["land_cover"].value_counts(normalize=True)*100).round(1))
"""),

    md("""
## 4. Exploratory data analysis

Four questions EDA has to answer before any model is trained:

1. **Is the target imbalanced?** (about 19 % positives -> accuracy is misleading.)
2. **Which features separate the classes?** (rainfall and antecedent moisture should.)
3. **Is anything leaking?** (a feature with |corr| near 1 is a red flag.)
4. **Are there seasonal artefacts?** (flood rate should peak in the monsoon.)
"""),
    code("""
eda.plot_target_balance(df)
eda.plot_feature_distributions(df)
eda.plot_correlation(df)
plt.show()
"""),
    code("""
print("Top |Spearman| correlations with the target:")
corr = df[NUMERIC_FEATURES + [TARGET]].select_dtypes("number").corr(method="spearman")[TARGET]
print(corr.drop(TARGET).sort_values(key=np.abs, ascending=False).round(3).to_string())
"""),
    code("""
print("Flood rate by month (%):")
print((df.groupby("month")[TARGET].mean()*100).round(1).to_string())
print("\\nFlood rate by prediction window (%):")
print((df.groupby("prediction_window_hr")[TARGET].mean()*100).round(1).to_string())
"""),
    code("""
eda.plot_land_cover(df)
eda.plot_rainfall_vs_flood(df)
plt.show()
"""),

    md("""
## 5. Feature engineering

Seven derived features encode hydrological reasoning that a linear model cannot
discover on its own: runoff potential, saturation pressure, concentration time,
flashiness, antecedent wetness and a cyclical month encoding.

They are **stateless and computed inside the pipeline**, so the dashboard applies
exactly the same transformation at inference time.
"""),
    code("""
engineered = add_engineered_features(df)
cols = ["runoff_index", "saturation_pressure", "concentration_time_hr",
        "flashiness_index", "antecedent_wetness", "month_sin", "month_cos"]
engineered[cols].describe().T.round(3)
"""),
    code("""
eng_corr = engineered[cols + [TARGET]].corr(method="spearman")[TARGET].drop(TARGET)
print("Correlation of engineered features with the target:")
print(eng_corr.sort_values(key=np.abs, ascending=False).round(3).to_string())
"""),

    md("""
## 6. Train/test split and cross-validation

* **Hold-out set (20 %)** — touched once, at the very end, for honest numbers.
* **Stratified 5-fold CV on the remaining 80 %** — keeps the positive rate the same
  in every fold and gives a mean ± std instead of one lucky split.

`stratify=y` matters: with 19 % positives, an unlucky split can shift the positive
rate by several points.
"""),
    code("""
from sklearn.model_selection import (train_test_split, StratifiedKFold,
                                     cross_val_score, cross_val_predict)
from floodrisk.features import make_feature_pipeline
from sklearn.linear_model import LogisticRegression

X = df.drop(columns=[TARGET]); y = df[TARGET]
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, stratify=y, random_state=42)
print("train:", X_train.shape, " test:", X_test.shape)
print("positive rate  train %.3f | test %.3f" % (y_train.mean(), y_test.mean()))

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
lr = make_feature_pipeline(scale=True)
lr.steps.append(("clf", LogisticRegression(max_iter=3000, class_weight="balanced")))
scores = cross_val_score(lr, X_train, y_train, cv=cv, scoring="roc_auc", n_jobs=-1)
print("\\n5-fold CV ROC-AUC:", np.round(scores, 4))
print("mean %.4f  std %.4f" % (scores.mean(), scores.std()))
"""),

    md("""
## 7. Overfitting and underfitting — a hands-on experiment

A decision tree's `max_depth` is the clearest dial between the two failure modes:

* depth 1-2 -> **underfitting**: both train and test accuracy are low.
* depth 5-10 -> the sweet spot.
* depth 20+ -> **overfitting**: training accuracy approaches 1.0 while test
  accuracy stalls or falls.

The gap between the curves is the overfitting gap, and it is why we tune
hyper-parameters with cross-validation instead of trusting training accuracy.
"""),
    code("""
from sklearn.tree import DecisionTreeClassifier

depths = [1, 2, 3, 5, 8, 12, 20, 30]
train_acc, test_acc = [], []
for d in depths:
    pipe = make_feature_pipeline(scale=False)
    pipe.steps.append(("clf", DecisionTreeClassifier(max_depth=d, random_state=42,
                                                     class_weight="balanced")))
    pipe.fit(X_train, y_train)
    train_acc.append(pipe.score(X_train, y_train))
    test_acc.append(pipe.score(X_test, y_test))

fig, ax = plt.subplots(figsize=(7, 4))
ax.plot(depths, train_acc, "o-", label="training accuracy")
ax.plot(depths, test_acc, "s-", label="test accuracy")
ax.set_xlabel("max_depth"); ax.set_ylabel("accuracy")
ax.set_title("Underfitting vs overfitting"); ax.legend(); plt.show()

for d, tr, te in zip(depths, train_acc, test_acc):
    print(f"depth {d:>2}: train {tr:.3f}  test {te:.3f}  gap {tr-te:+.3f}")
"""),

    md("""
## 8. Threshold selection

The model outputs a probability; a threshold turns it into a class. At 0.5 we
maximise neither recall nor any sensible cost function. Because a missed flood is
the expensive error, we lower the threshold until recall is acceptable — and we
choose it on **out-of-fold** predictions so the test set stays untouched.

`F_beta` with beta = 2 weights recall twice as heavily as precision:

F_beta = (1 + b^2) * (P * R) / (b^2 * P + R)
"""),
    code("""
from floodrisk.evaluate import (classification_metrics, best_threshold_fbeta,
                                threshold_for_recall, plot_threshold_analysis)

oof_prob = cross_val_predict(lr, X_train, y_train, cv=cv,
                             method="predict_proba", n_jobs=-1)[:, 1]

t_f2, f2 = best_threshold_fbeta(y_train, oof_prob, beta=2.0)
t_90 = threshold_for_recall(y_train, oof_prob, 0.90)
print(f"F2-optimal threshold   : {t_f2:.2f}  (F2 = {f2:.3f})")
print(f"Threshold for 90% recall: {t_90:.2f}")

for t in [0.5, t_f2, t_90]:
    m = classification_metrics(y_train, oof_prob, t)
    print(f"t={t:.2f} -> recall {m['recall']:.3f} | precision {m['precision']:.3f} "
          f"| FN {m['fn']} | FP {m['fp']}")
"""),
    code("""
plot_threshold_analysis(y_train, oof_prob, t_f2)
plt.show()
"""),

    md("""
## 9. Model comparison

The full grid search over seven algorithms is run by `scripts/run_training.py`
(a couple of minutes) and stored in `models/metrics.json`. Here we read the
artefact rather than retraining, so the notebook stays fast and reproducible.

Ranking rule: `0.40*recall + 0.25*F1 + 0.25*ROC-AUC + 0.10*precision`.
"""),
    code("""
from floodrisk.compare import build_comparison_table, to_markdown, key_findings

metrics = json.loads(METRICS_PATH.read_text())
table = build_comparison_table(metrics)
print("Best model:", metrics["best_model"], "| threshold:", metrics["decision_threshold"])
print(to_markdown(table))
"""),
    code("""
for line in key_findings(table):
    print("-", line)
"""),

    md("""
## 10. Error analysis: false negatives

A false negative is a flood the system did not warn about. Three questions:

1. **How many, and what do they look like?** (`false_negative_profile.csv`)
2. **Where do they happen?** If one station dominates, that regime is
   under-represented in training.
3. **At which lead time?** Long windows are harder; recall should degrade.

The remedy is not "more tuning": it is lowering the threshold, adding features that
describe the missed regime, or collecting more positives from that regime.
"""),
    code("""
fn_profile = pd.read_csv(ROOT / "models" / "false_negative_profile.csv")
fn_profile
"""),
    code("""
fn_loc = pd.read_csv(ROOT / "models" / "false_negatives_by_location.csv")
fn_loc.sort_values("missed_floods", ascending=False).head(10)
"""),
    code("""
worst = pd.read_csv(ROOT / "models" / "false_negatives_worst_cases.csv")
print("Most dangerous misses (real floods scored lowest):")
worst.head(10)
"""),

    md("""
## 11. Lead-time evaluation

"Flash flood in the next 1 h" and "in the next 24 h" are different questions.
Reporting one aggregate recall hides that. Skill is broken out per window — if
recall collapses at 24 h, the system is only trustworthy at short lead times.
"""),
    code("""
lead = pd.DataFrame(metrics["lead_time"])
print(lead.round(3).to_string(index=False))
from floodrisk.evaluate import plot_lead_time
plot_lead_time(lead); plt.show()
"""),

    md("""
## 12. Location-wise risk

Aggregating predicted probability per station turns the classifier into something
a district control room can act on: a ranked list of places at risk for the same
weather scenario.
"""),
    code("""
loc = pd.read_csv(ROOT / "models" / "location_risk.csv")
loc.head(14)[["location_name", "state", "elevation_m", "mean_flood_probability",
              "observed_flood_rate", "predicted_alert_rate", "risk_rank"]]
"""),

    md("""
## 13. Explainability

Feature importance answers "what did the model rely on?", which is how we catch a
model that learned a shortcut rather than hydrology.
"""),
    code("""
fi = pd.DataFrame(metrics.get("feature_importance", []))
print(fi.head(12).to_string(index=False))
"""),
    code("""
from floodrisk.explain import permutation_table, HAS_SHAP
from floodrisk.predict import FloodRiskPredictor

predictor = FloodRiskPredictor.load()
perm = permutation_table(predictor.pipeline, X_test, y_test, n_repeats=3, sample=2000)
print(perm.head(12).round(4).to_string(index=False))
print("\\nSHAP available:", HAS_SHAP)
"""),

    md("""
## 14. Inference on a new observation

Exactly what the Streamlit dashboard does: build a record, hand it to the saved
pipeline, get a probability, apply the stored threshold, then band the probability
into a human-readable risk level.

Note the separation: `prediction` (0/1) is the model's output; `risk_level` is a
display convention.
"""),
    code("""
record = {
    "rainfall_intensity_mm_hr": 42.0,
    "cumulative_rainfall_mm": 185.0,
    "prev_rainfall_history_mm": 160.0,
    "soil_moisture_pct": 41.0,
    "slope_deg": 29.0,
    "elevation_m": 1875,
    "river_proximity_m": 380,
    "drainage_density_km_per_km2": 3.4,
    "temperature_c": 19.0,
    "humidity_pct": 92.0,
    "land_cover": "Urban",
    "prediction_window_hr": 3,
    "month": 8,
    "latitude": 30.555,
    "longitude": 79.564,
}
result = predictor.predict_one(record)
for k, v in result.items():
    print(f"{k:<18}: {v}")
"""),
    code("""
predictor.explain_one(record).head(8)
"""),

    md("""
## 15. Conclusions

**What worked.** Tree ensembles (XGBoost, Gradient Boosting, Random Forest) reach
the best trade-off; logistic regression is a close, fully interpretable baseline —
always report it, because a black box that is 1 % better is often not worth the
loss of explanation.

**What mattered more than the algorithm.** (a) handling the class imbalance,
(b) choosing the threshold for recall rather than 0.5, (c) the antecedent-moisture
features, (d) season-matched negatives.

**What must be said honestly.** With the simulated dataset these numbers measure
the *pipeline*, not real forecast skill. Replacing the CSV with a merged real
dataset (see `docs/PROVENANCE.md`) is the next step, and the code does not change.
"""),
]


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    notebook = {
        "cells": CELLS,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python",
                           "name": "python3"},
            "language_info": {"name": "python", "version": "3.12"},
            "title": "Flash-Flood Risk Prediction - ML experiments",
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    OUT.write_text(json.dumps(notebook, indent=1), encoding="utf-8")
    print(f"[notebook] wrote {OUT}  ({len(CELLS)} cells)")


if __name__ == "__main__":
    main()

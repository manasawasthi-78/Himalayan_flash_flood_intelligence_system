# The 20 Concepts, Taught Properly

Every section follows the same shape: **idea in plain language → the maths → the code
in this project → why it matters here → the mistake to avoid.** Read it once before
the viva and once again the night before.

All snippets assume:

```python
import numpy as np, pandas as pd
from floodrisk.preprocessing import load_and_clean
from floodrisk.config import CLEAN_DATASET_PATH, TARGET
df = load_and_clean(CLEAN_DATASET_PATH, verbose=False)
```

---

## 1. What supervised learning actually is

**Plain.** You show the computer many examples where you already know the answer
(inputs → label), and it finds a rule that maps one to the other. The "supervision"
is the labels.

**Maths.** We search a family of functions $f_\theta$ for the parameters $\theta$ that
minimise the average loss over the training examples:

$$\hat\theta = \arg\min_\theta \frac{1}{n}\sum_{i=1}^{n} L\big(y_i, f_\theta(x_i)\big)$$

**Code.**
```python
from sklearn.linear_model import LogisticRegression
model = LogisticRegression(max_iter=3000)
model.fit(X_train, y_train)          # this line *is* supervised learning
```

**Here.** `y` is `flood_within_window`; `X` is rainfall, soil, terrain, etc. The model
never sees a rule about slopes — it infers one from labelled examples.

**Mistake.** Saying "the model understands hydrology". It understands *correlations in
your data*, which is a much weaker claim.

---

## 2. Classification vs regression

| | Regression | Classification |
|---|---|---|
| Output | a number on a continuous scale | a class (or a probability of a class) |
| Loss | squared error, absolute error | log-loss, hinge loss |
| Metric | RMSE, MAE, R² | accuracy, precision, recall, F1, AUC |
| Example here | "peak discharge = 430 m³/s" | "flood = yes/no" |

**Why we chose classification.** The product is a warning: alert or don't alert. That is
a decision, and classification predicts the decision directly. It also lets us tune the
error trade-off explicitly (§8, §14).

**Code.**
```python
# regression target would have looked like this
y_reg = df["peak_discharge_m3s"]        # we do NOT have this column
# classification target (what we use)
y_cls = df[TARGET]                      # 0 / 1
```

---

## 3. Binary classification

**Plain.** Exactly two classes. Internally the model produces a score, squashes it into
a probability in [0, 1], and a threshold turns that probability into 0 or 1.

**Maths.** Logistic regression models the log-odds linearly and applies the sigmoid:

$$z = w^\top x + b, \qquad p = \sigma(z) = \frac{1}{1+e^{-z}}$$

**Code.**
```python
p = model.predict_proba(X_test)[:, 1]   # probability of class 1
y_hat = (p >= 0.5).astype(int)          # thresholding is *your* decision, not the model's
```

**Here.** This distinction is central to the whole project: the model outputs a
probability, and the *threshold* is an operational policy. We set it to 0.27 (not 0.5)
because missed floods are expensive.

---

## 4. Dataset collection

**Plain.** Where the numbers come from determines what you can claim. In flood ML there
are three families of source: (a) satellite/reanalysis grids (features), (b) event
catalogues (labels), (c) government gauge networks (both, but restricted).

**This project.** Features from IMD/GPM (rain), C3S (soil moisture), SRTM (terrain),
HydroSHEDS (rivers), WorldCover (land cover), ERA5-Land (met); labels from DFO/Global
Flood Database. Because no single file has everything, the table is built by a
**spatial-temporal join** — see `docs/PROVENANCE.md`.

**Honesty rule.** If you use a simulator, label it in the data and in the report
(`is_synthetic = 1`). Every figure in this repo therefore carries the caveat.

---

## 5. Dataset preparation

**Plain.** Raw data is not a matrix. Preparation means: consistent column names, correct
dtypes, one row per observation, no duplicates, and a documented label definition.

**Code.**
```python
from floodrisk.preprocessing import load_and_clean, save_clean
clean = load_and_clean("data/raw/flood_risk_raw.csv")
save_clean(clean)
```

What it does, in order: standardise headers → drop duplicates → coerce numerics →
canonicalise categories → convert impossible values to NaN → derive `month`/`year` →
drop rows without a label.

**Mistake.** Cleaning the full dataset and *then* splitting. Every statistic computed
during cleaning (medians, bounds) becomes a tiny leak. Here cleaning is stateless and
imputation lives inside the pipeline.

---

## 6. Feature selection vs feature engineering

**Selection** = *drop* columns that add noise. **Engineering** = *create* columns that
express domain knowledge.

**Why select.** Irrelevant features inflate variance (especially for KNN and SVM) and
make explanations murky. Tools: correlation filter, mutual information, L1 penalty,
permutation importance.

**Why engineer.** A linear model cannot invent `rainfall × slope`. We give it:

| Feature | Formula | Meaning |
|---|---|---|
| `runoff_index` | cumulative × runoff_coeff(land cover) | rain that becomes runoff |
| `saturation_pressure` | soil moisture × cumulative / 100 | rain onto already-wet soil |
| `concentration_time_hr` | river_km / (0.35 + 0.08·slope) | how fast water reaches the channel |
| `flashiness_index` | intensity × slope / 10 | steep + intense = flashy |
| `antecedent_wetness` | prev7 / (soil moisture + 1) | catchment priming |
| `month_sin`, `month_cos` | sin/cos(2π·month/12) | cyclical seasonality |

**Code.**
```python
from floodrisk.features import add_engineered_features
add_engineered_features(df)[["runoff_index", "flashiness_index"]].describe()
```

**Mistake.** Engineering a feature that uses the label (e.g. "cumulative rain on days
that flooded") — instant leakage, gorgeous metrics, worthless model.

---

## 7. Exploratory Data Analysis

**Plain.** Look before you model. EDA answers: how imbalanced is the target, which
features separate the classes, is anything constant, is anything leaking, is there a
time pattern?

**Code.**
```python
from floodrisk import eda
summary = eda.basic_summary(df)
eda.plot_target_balance(df); eda.plot_correlation(df); eda.plot_feature_distributions(df)
```

**What it told us.** 19.0 % positives (1:4.26) → accuracy is misleading. Rainfall
intensity ρ = 0.59, cumulative ρ = 0.57, 7-day history ρ = 0.55, soil moisture ρ = 0.43
→ the physically expected order. Flood rate rises with the prediction window
(12.7 % → 24.1 %). Land cover orders risk urban > barren > agriculture > grassland >
forest.

**Mistake.** Skipping EDA and discovering the imbalance only after your model reports
94 % accuracy by predicting "no flood" every time.

---

## 8. Data cleaning and missing values

**Plain.** Missing data is information. Three options: delete, impute, or model the
missingness. Deleting rows is only safe when the missing share is small AND random.

**Maths.** Mean imputation preserves the mean but shrinks variance; median imputation is
robust to skew; `IterativeImputer`/KNN imputation uses other columns but is slower and
can leak if fitted before the split.

**Code (correct way).**
```python
from floodrisk.features import build_preprocessor
pre = build_preprocessor(scale=True)
pre.fit(X_train)                 # statistics from TRAIN only
X_test_t = pre.transform(X_test) # applied unchanged to test
```

**Here.** 1–3.5 % missing in six columns. `SimpleImputer(strategy="median")` inside the
`ColumnTransformer`, fitted per training fold. Impossible values (soil moisture 130 %)
are set to NaN first, then imputed — they are sensor failures, not measurements.

---

## 9. Encoding categorical variables

**Plain.** Models eat numbers. `land_cover` has six values; there is no natural order, so
one-hot encoding is correct.

**Maths.** One-hot replaces one column with six indicator columns: exactly one is 1.
Ordinal encoding (0..5) would invent a false order ("Urban > Forest") which a linear
model would take seriously.

**Code.**
```python
from sklearn.preprocessing import OneHotEncoder
OneHotEncoder(handle_unknown="ignore", sparse_output=False)
```
`handle_unknown="ignore"` means a new class at inference time becomes all-zeros instead
of crashing the dashboard.

**Mistake.** One-hot encoding a high-cardinality column (e.g. 5,000 station ids) —
thousands of sparse features, guaranteed overfitting. For location we instead use
latitude/longitude as continuous numbers.

---

## 10. Feature scaling and normalisation

**Plain.** Bring features to a comparable range so that no feature dominates a distance
or a gradient.

**Maths.**
- Standardisation: $z = (x - \mu)/\sigma$ → mean 0, std 1.
- Min–max: $x' = (x - \min)/(\max - \min)$ → [0, 1].

**Who needs it.** Logistic Regression (regularisation + gradient), SVM (kernel distances),
KNN (distances). **Who doesn't.** Trees — a split is a threshold on one feature; monotone
rescaling cannot change the split. This project only scales where needed:

```python
"Logistic Regression": (..., True)   # needs_scaling
"Random Forest":       (..., False)
```

**Mistake.** Fitting the scaler on all the data. The test set's mean must not influence
the training transform.

---

## 11. Train–test split

**Plain.** Keep some data the model never sees, so your reported score is an estimate of
performance on new data.

**Maths.** With 20 % held out and 16,800 rows we test on 3,360 rows. The standard error of
an accuracy estimate is roughly $\sqrt{p(1-p)/n} \approx 0.007$ — so differences below
~1.5 points are noise, which is why we compare with the same split.

**Code.**
```python
from sklearn.model_selection import train_test_split
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, stratify=y, random_state=42)
```

**`stratify=y`** keeps the 19 % positive rate identical in both halves. Without it, an
unlucky split shifts the base rate and every metric with it.

---

## 12. Cross-validation

**Plain.** One split is one opinion. K-fold CV trains K times on K−1 folds and validates
on the remaining fold, then averages — a mean *and* a standard deviation.

**Maths.** $\text{CV} = \frac{1}{K}\sum_{k=1}^{K} \text{score}_k$, with $K=5$ here.

**Code.**
```python
from sklearn.model_selection import StratifiedKFold, cross_val_score
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
scores = cross_val_score(pipe, X_train, y_train, cv=cv, scoring="roc_auc", n_jobs=-1)
print(scores.mean(), scores.std())
```

**Mistake.** Cross-validating *after* tuning on the full training set — the CV score then
includes the tuning, and is optimistically biased. Correct order: tune **inside** each
fold (`GridSearchCV(cv=...)`), which is what `train.py` does.

---

## 13. Model training and prediction

**Plain.** `fit` estimates parameters; `predict` applies them. Everything the model needs
must travel with it — including the imputer and the scaler.

**Code.**
```python
pipe = make_feature_pipeline(scale=True)
pipe.steps.append(("clf", LogisticRegression(max_iter=3000, class_weight="balanced")))
pipe.fit(X_train, y_train)
prob = pipe.predict_proba(X_test)[:, 1]
```

**Why one Pipeline object?** Because `joblib.dump(pipe)` then gives you a single artefact
that reproduces *exactly* the training-time transformation at inference. Splitting the
steps across files is how "works in the notebook, wrong in production" happens.

**`class_weight="balanced"`** reweights the loss inversely to class frequency, so the 19 %
positives are not drowned by the 81 % negatives.

---

## 14. Hyperparameter tuning

**Plain.** Parameters are learned from data; *hyper*parameters are chosen by you (tree
depth, C, k, learning rate). Tuning = searching that grid and judging each candidate by
cross-validated performance.

**Maths.** GridSearchCV evaluates the Cartesian product of the grid; cost = |grid| × K
fits. We score on ROC-AUC and refit the best:

```python
GridSearchCV(pipe, grid, scoring={"recall":"recall","roc_auc":"roc_auc"}, refit="roc_auc", cv=cv)
```

**Here.** Small, purposeful grids — e.g. Random Forest `max_depth ∈ {None, 12} ×
min_samples_leaf ∈ {1, 4}`; KNN `k ∈ {9, 21}`. Deliberately small: on 13k rows, gains
beyond this are within noise.

**Mistake.** Tuning on the test set, then reporting the test score. That number is a
training score wearing a costume.

---

## 15. Confusion matrix

**Plain.** The 2×2 table of what actually happened vs what you predicted.

```
                    predicted 0        predicted 1
actual 0            TN                 FP  (false alarm)
actual 1            FN (missed!)       TP
```

**Code.**
```python
from sklearn.metrics import confusion_matrix
tn, fp, fn, tp = confusion_matrix(y_test, y_hat).ravel()
```

**Here (best model, test set).** TN 2,643 · FP 78 · FN 55 · TP 584 — see
`reports/figures/10_confusion_matrix.png`.

**Why it matters more than any single number.** Accuracy hides *which* error you make.
For flood warning, the bottom-left cell is the one with a body count.

---

## 16. Accuracy, precision, recall, F1

**Maths.**

$$\text{Accuracy}=\frac{TP+TN}{N}\quad
\text{Precision}=\frac{TP}{TP+FP}\quad
\text{Recall}=\frac{TP}{TP+FN}\quad
F_1=2\frac{P R}{P+R}$$

**Plain.**
- Accuracy: overall hit rate. Useless under imbalance (predicting "no flood" always gives ~81 %).
- Precision: when we cry wolf, how often are we right? Controls **false alarms**.
- Recall: of all real floods, how many did we catch? Controls **missed floods**.
- F1: harmonic mean — punishes a model that is good at one and bad at the other.

**Here.** Recall 0.914, precision 0.882, F1 0.898 — a deliberate trade: we accept 78
false alarms to reduce missed floods to 55.

**Mistake.** Reporting accuracy alone. It is the single most common way to make a bad
flood model look good.

---

## 17. ROC curve and AUC

**Plain.** Sweep the threshold from 0 to 1. At each one, plot True Positive Rate
(recall) against False Positive Rate. The area under that curve is AUC.

**Maths.** $\text{AUC} = P(\text{score}_{flood} > \text{score}_{no\ flood})$ — the
probability that a random flood is ranked above a random non-flood. 0.5 = random,
1.0 = perfect ranking.

**Code.**
```python
from sklearn.metrics import roc_curve, roc_auc_score
fpr, tpr, thr = roc_curve(y_test, prob)
print(roc_auc_score(y_test, prob))
```

**Threshold-free** is AUC's virtue (it judges ranking quality) and its weakness (it ignores
the operating point you actually deploy). With rare positives, prefer **PR-AUC**:
precision-recall ignores the huge TN count that flatters ROC.

**Here.** Best ROC-AUC 0.964, PR-AUC 0.942 — both far above the 0.19 no-skill baseline.

---

## 18. Overfitting and underfitting

**Plain.** Underfit = too simple, wrong on train *and* test. Overfit = memorises train,
fails on test. The gap between train and test score is the diagnostic.

**Maths.** Total error = bias² + variance + irreducible noise. More capacity lowers bias,
raises variance. Regularisation (L2, max_depth, min_samples_leaf) trades bias for variance.

**Code (the experiment in the notebook).**
```python
for d in [1, 2, 3, 5, 8, 12, 20, 30]:
    pipe = make_feature_pipeline(scale=False)
    pipe.steps.append(("clf", DecisionTreeClassifier(max_depth=d, random_state=42)))
    pipe.fit(X_train, y_train)
    print(d, pipe.score(X_train, y_train), pipe.score(X_test, y_test))
```
Unlimited-depth single trees reach ~1.00 train accuracy and clearly worse test accuracy —
the textbook picture. Random Forest fixes it by averaging many decorrelated trees.

**Mistake.** "Fixing" overfitting by testing on the test set repeatedly. That converts
overfitting into *test-set overfitting*, which is harder to detect.

---

## 19. Feature importance and explainability

**Three methods, three questions.**

1. **Impurity importance** — how much each feature reduced tree impurity.
   Fast, biased toward high-cardinality/continuous features.
2. **Permutation importance** — shuffle one column on held-out data, measure the AUC drop.
   Model-agnostic; measures *predictive* reliance.
3. **SHAP** — Shapley values from cooperative game theory. For each row, each feature gets
   an exact contribution that sums (with the base value) to the prediction.

**Code.**
```python
from floodrisk.explain import feature_importance_table, permutation_table, shap_summary
feature_importance_table(pipe).head(10)
permutation_table(pipe, X_test, y_test, n_repeats=5).head(10)
shap_summary(pipe, X_test)          # returns a figure + mean|SHAP| table
```

**Local explanation** (what the dashboard shows) uses one-feature-at-a-time sensitivity:
replace a feature with a "typical monsoon day" value and watch the probability move.

**Here.** Rainfall intensity, cumulative rainfall, 7-day history and soil moisture lead —
matching the physics. Terrain features are secondary but act as multipliers.

**Mistake.** Treating importance as causation. "Slope has low importance" does not mean
slope is irrelevant to floods; it means *within this sample*, slope varies less than
rainfall does.

---

## 20. False-negative analysis and model comparison

**False negatives** are the floods you missed. Analyse them like a detective:

```python
from floodrisk.evaluate import false_negative_analysis
fn = false_negative_analysis(X_test.assign(**{TARGET: y_test}), prob, threshold=0.27)
fn["profile"]      # missed vs caught vs false alarms: mean feature values
fn["by_location"]  # which stations are systematically missed
fn["worst_cases"]  # real floods scored lowest
```

**Here.** 55 missed of 639 (FN rate 0.086). Missed floods have *lower* rainfall and soil
moisture than caught ones — the model is cautious in the mid-range. Remedies: lower the
threshold, add features describing that regime, or gather more positives there. **Not**
more tuning on the test set.

**Comparison protocol** (the only fair one):
1. Same split, same seed, same preprocessing.
2. Tune each model with the same CV protocol.
3. Pick one threshold rule and apply it to all.
4. Rank by a metric that reflects the cost structure — here
   `0.40·recall + 0.25·F1 + 0.25·ROC-AUC + 0.10·precision`.

**Mistake.** Comparing models tuned with different effort. A grid-searched SVM beating a
default logistic regression tells you about your effort, not about the algorithms.

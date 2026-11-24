# Viva Questions & Answers

46 questions, grouped the way an examiner actually probes: concepts → data → method →
results → engineering → hard questions. Short answers are the ones to say out loud;
the elaboration is for follow-ups.

---

## A. Fundamentals

**1. What is supervised learning?**
Learning a mapping from inputs to labels using examples where the label is known.
Formally we minimise an average loss over the training set: `θ̂ = argmin (1/n) Σ L(yᵢ, f_θ(xᵢ))`.
Here the labels are `flood_within_window ∈ {0, 1}`.

**2. Why is this classification and not regression?**
The product is a decision (alert / no alert), not a continuous quantity. Regression would
need peak discharge or flood depth from stream gauges, which we do not have. Classification
also lets us tune the error trade-off directly, which is the whole point of a warning system.

**3. What is binary classification?**
Two classes. The model produces a probability for class 1; a threshold converts it to a
label. In this project the model outputs P(flood) and the threshold is 0.27, not 0.5.

**4. What is the difference between a parameter and a hyperparameter?**
Parameters are learned from data (logistic weights, tree split points). Hyperparameters are
set before training (tree depth, `C`, `k`, learning rate) and chosen by cross-validated search.

**5. What does "training" mean for logistic regression?**
Maximising the log-likelihood, equivalently minimising log-loss:
`L = -(1/n) Σ [y log p + (1-y) log(1-p)]`, with `p = σ(wᵀx + b)`. Convex, so a global
optimum exists — one reason it is a reliable baseline.

**6. Why not deep learning?**
Tabular data with ~17k rows and 15 features is exactly where gradient-boosted trees and
SVMs win. A neural network would add hyperparameters, need far more data, and lose the
interpretability that a disaster-management stakeholder requires. Deep learning earns its
place with sequences (rainfall time series, radar nowcasts) — that is the future-work item.

---

## B. Data

**7. Where does your data come from?**
The bundled dataset is **simulated** by a physics-informed generator and labelled
`is_synthetic = 1` throughout. The real construction path joins IMD 0.25° rainfall, GPM
IMERG, C3S soil moisture, SRTM DEM, HydroSHEDS rivers, ESA WorldCover and DFO/Global Flood
Database event labels — documented in `docs/PROVENANCE.md`.

**8. So are your results real?**
No, and I will not claim they are. They demonstrate that the pipeline is correct,
reproducible and leakage-free. Real skill requires the merge and retrain, which the code
supports without modification.

**9. Why is there no ready-made dataset?**
Because features and labels live in different products: satellite grids give rain, soil
moisture and terrain but not "did a flood happen"; event catalogues (DFO, EM-DAT) give
floods with coordinates and dates but no terrain or soil. The table must be built by a
spatial-temporal join.

**10. How do you handle missing values, and why there?**
`SimpleImputer(strategy="median")` inside the `ColumnTransformer`, fitted per training fold.
Median because rainfall and soil moisture are right-skewed; inside the pipeline because
computing a median over the whole dataset would leak test statistics into training.

**11. Why not drop rows with missing values?**
Six columns carry 1–3.5 % missing each; dropping rows across all of them would remove a
large fraction of the data and bias the sample towards well-instrumented stations.

**12. How did you treat impossible values like soil moisture = 130 %?**
They are set to NaN first (physical bounds in `config.PHYSICAL_BOUNDS`) and then imputed.
Keeping 130 % would distort scaling and the saturation feature; silently clipping it would
invent a measurement that was never taken.

**13. Why one-hot encode land cover instead of label encoding?**
Land cover has no order. Label encoding would tell a linear model that "Urban (5) > Forest
(0)", inventing a numeric relationship. One-hot avoids that; `handle_unknown="ignore"`
keeps the dashboard from crashing on an unseen class.

**14. What is data leakage, and where could it occur here?**
Any information in training that would not be available at prediction time. Three risks:
(a) imputing/scaling before the split, (b) using the event period itself in the "previous
7 days" feature, (c) tuning the threshold on the test set. All three are prevented:
imputation is inside the pipeline, the 7-day window ends before the forecast window, and
the threshold is chosen on out-of-fold training predictions.

**15. Why did you engineer features if trees can learn interactions?**
For fairness and explainability: a linear model or SVM cannot construct `rainfall × slope`,
so giving all seven models the same physically meaningful features makes the comparison a
comparison of *algorithms*, not of feature access. It also produces features a hydrologist
can sanity-check (concentration time, flashiness).

**16. What is the difference between feature selection and feature engineering?**
Selection removes columns that add noise or redundancy (correlation filter, L1, permutation
importance). Engineering creates new columns from domain knowledge. This project does both:
7 engineered features added, location represented by latitude/longitude rather than 14
one-hot station ids.

---

## C. Method

**17. Why 80/20 and not 70/30?**
With 16,800 rows, 20 % gives 3,360 test rows — enough for a standard error around 0.007 on
accuracy while keeping 13,440 for training. The split is stratified so the 19 % positive
rate is identical in both halves.

**18. Why stratified splitting and stratified K-fold?**
With 19 % positives, an unlucky random split shifts the base rate by a percentage point or
more, which changes every metric. Stratification holds the class ratio constant in every
fold.

**19. What does cross-validation buy you?**
A distribution instead of a point estimate: 5-fold CV gives mean ± std, exposing whether a
model's advantage is real or a split artefact. Here the top four models are within noise of
each other, which is an honest and important finding.

**20. Where exactly is the hyperparameter search run?**
`GridSearchCV(cv=StratifiedKFold(5))` **inside** the training set. The test set never
participates in tuning, threshold selection or model choice.

**21. Why tune on ROC-AUC rather than accuracy?**
Accuracy is insensitive under imbalance and threshold-dependent. ROC-AUC measures ranking
quality across all thresholds, which is what a probability-producing model should be judged
on during model selection. The operational threshold is chosen separately afterwards.

**22. Why standardise features for SVM and KNN but not for trees?**
RBF-SVM and KNN compute distances; an unscaled `elevation_m` (0–4000) would swamp
`soil_moisture_pct` (0–60). Trees split one feature at a time and are invariant to monotone
rescaling, so scaling is unnecessary (it costs nothing but compute).

**23. Explain the SVM kernel choice.**
RBF maps inputs into an infinite-dimensional space, so the decision boundary can be
non-linear without explicit feature construction. `C` controls the margin/regularisation
trade-off and `gamma` the influence radius; both were grid-searched.

**24. Why is the decision tree the weakest model?**
A single tree is high-variance: it fits the training sample's noise. Its training accuracy
approaches 1.0 while its test accuracy is the lowest of the seven. Bagging (Random Forest)
and boosting (GB, XGBoost) fix exactly this.

**25. How does Random Forest differ from Gradient Boosting?**
Random Forest grows many deep trees **in parallel** on bootstrap samples with random feature
subsets, then averages (variance reduction). Boosting grows shallow trees **sequentially**,
each fitting the residual of the previous ensemble (bias reduction). Boosting usually wins on
tabular data but is more sensitive to hyperparameters and outliers.

**26. What does `class_weight="balanced"` do?**
Reweights the loss by inverse class frequency, so the 81 % negatives do not dominate the
objective. Equivalent in effect to oversampling, without duplicating rows.

---

## D. Evaluation

**27. Why is accuracy a bad headline metric here?**
Because 81 % of rows are "no flood". A constant predictor scores 0.81 accuracy while
catching zero floods. Accuracy is reported only for completeness.

**28. Define precision, recall and F1 for this problem.**
Recall = TP/(TP+FN): of real floods, how many did we warn about. Precision = TP/(TP+FP): of
our warnings, how many were real. F1 = harmonic mean, penalising a model that is good at one
and poor at the other.

**29. Why do you prioritise recall?**
A false negative is an unwarned flood — potential loss of life. A false positive is a
wasted evacuation or a needless alert. The costs are asymmetric, so the threshold is lowered
until recall is acceptable.

**30. What is the false-negative rate, and what is yours?**
FNR = FN/(TP+FN) = 1 − recall. Ours is **0.086**: 55 missed floods out of 639 in the test set.

**31. Explain the confusion matrix of your best model.**
TN 2,643 · FP 78 · FN 55 · TP 584. So 584 of 639 floods were warned (91.4 % recall), 78
alarms were false (precision 88.2 %).

**32. What is ROC-AUC, in words?**
The probability that a randomly chosen flood receives a higher predicted probability than a
randomly chosen non-flood. 0.5 is random, 1.0 is perfect. Ours is 0.964.

**33. Why also report PR-AUC?**
With rare positives, ROC is flattered by the huge number of true negatives. Precision-recall
focuses on the positive class, so it is the more informative curve when the event is rare.
Ours is 0.942 against a 0.19 no-skill baseline (the positive rate).

**34. Your threshold is 0.27. Why not 0.5?**
0.5 is a convention, not an optimum. 0.27 maximises F₂ (recall weighted twice as heavily as
precision) on out-of-fold predictions, which matches the operational cost of a missed flood.
At 0.5 recall would be lower; the trade is explicit and measured.

**35. Can you justify that threshold to a district officer?**
Yes: "at this cut-off you get 91 of every 100 real floods warned, and about 12 false alarms
per 100 warnings. Raising it reduces false alarms and misses more floods; lowering it does
the reverse." That is a policy conversation the model supports, not replaces.

**36. What is the difference between CV score and test score?**
CV estimates performance on unseen folds during development; the test score is the single
unbiased measurement after all decisions are frozen. A large gap between them would signal
selection overfitting. Ours are close (CV AUC ≈ 0.95–0.96, test 0.964).

---

## E. Analysis & interpretation

**37. What did your feature-importance analysis show?**
Rainfall intensity, cumulative rainfall, the 7-day antecedent history and soil moisture
dominate — the physically expected order. Terrain features (slope, river proximity, drainage
density) are secondary globally but act as multipliers: they matter most when rainfall is
already high.

**38. Which importance method do you trust, and why?**
Permutation importance on held-out data, because it measures the actual drop in ROC-AUC when
a feature is destroyed — it is model-agnostic and measures predictive reliance. Impurity
importance is biased towards continuous, high-cardinality features. SHAP is the most detailed
(it attributes per row) but is an explanation of the model, not of the world.

**39. What is SHAP?**
Shapley values from cooperative game theory: the contribution of each feature to a specific
prediction, computed as its average marginal contribution over all orderings of features.
For tree ensembles `TreeExplainer` computes them exactly; for the SVM winner we use
`PermutationExplainer`, which is model-agnostic and bounded in cost.

**40. What did the false-negative analysis reveal?**
55 missed floods, 8.6 % of positives. Missed cases have *lower* cumulative rainfall and
*lower* soil moisture than caught ones, i.e. the model is cautious in the mid-range. The
remedies are: lower the threshold (accept more alarms), add features that describe that
regime, or collect more positives there — never tune on the test set.

**41. What is lead-time evaluation, and what did it show?**
Skill broken out by forecast window (1/3/6/12/24 h) instead of one aggregate number. Recall
rises from 0.894 at 1 h to 0.972 at 24 h — because a longer window contains more
opportunities for an event, so the label itself is easier. Important caveat: this is a
property of the label definition, not evidence that 24 h forecasting is easy in reality.

**42. How do you produce location-wise risk?**
Score every station under a common weather scenario, aggregate mean predicted probability
and alert rate per station, and rank them. That converts a per-row classifier into a
priority list for a control room, and the map makes the spatial pattern visible.

---

## F. Engineering & honesty

**43. How is the model deployed?**
As a `joblib` bundle containing the **entire** sklearn Pipeline (feature engineering →
imputation → scaling → one-hot → classifier) plus the tuned threshold and metadata. The
dashboard loads it and calls `predict_proba`; no preprocessing is duplicated in the UI,
which is what prevents train/serve skew.

**44. How do you know the results are reproducible?**
Every stochastic step is seeded (`random_state = 42`): the split, the CV folds, the models,
the permutation importance. Re-running the scripts regenerates byte-comparable metrics.

**45. What are the limitations of this work?**
(a) Headline metrics come from simulated data. (b) 14 stations, not a grid. (c) Static
terrain cannot explain event-to-event variation alone. (d) No hydrological routing. (e) Event
catalogues carry reporting bias towards populated areas. (f) Risk bands are a UI convention,
not a trained class. (g) Threshold chosen by F₂ encodes a cost assumption that stakeholders
should confirm.

**46. What would you do with three more months?**
Merge the real datasets and retrain; validate by catchment and by year (spatial and temporal
CV); calibrate probabilities (isotonic/Platt) so "70 %" means 7 in 10; add rainfall time-series
models (LSTM) for short lead times; and run a trial with a district control room to learn the
real cost ratio, which would set the threshold properly.

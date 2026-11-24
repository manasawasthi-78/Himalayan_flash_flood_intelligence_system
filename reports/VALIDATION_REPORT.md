# Validation Report — Generalisation on Simulated and Real Data

> **Headline honesty statement.** Every number in this report is computed on a
> **simulated** dataset (`is_synthetic = 1`). They quantify how the pipeline
> behaves and how much a random split flatters it. They are **not** evidence of
> real-world predictive performance, and must never be quoted as such.

## 1. What was tested

| Scheme | What changes in the test set | Why it matters |
|---|---|---|
| Random 80/20 | nothing — same stations, same years | the standard (optimistic) benchmark |
| Leave-station-out | a station never seen in training | can this transfer to a *new location*? |
| Leave-state-out | a whole region unseen | can this transfer to a *new district*? |
| Temporal | future years only | can this be used *forward in time*? |

Dataset: 16,800 rows, 14 stations, 6 states, 2015–2024.
Models: Logistic Regression, Random Forest, XGBoost (representative subset for tractability).
Metrics are reported at threshold 0.5 so the schemes are comparable; the tuned
threshold in the main run is a separate operational policy.

## 2. Results

### 2.1 Mean over models, per scheme

| scheme | recall | precision | f1 | roc_auc |
|---|---|---|---|---|
| random | 0.8722 | 0.8860 | 0.8761 | 0.9623 |
| state | 0.8550 | 0.8831 | 0.8595 | 0.9630 |
| station | 0.8809 | 0.8728 | 0.8735 | 0.9599 |
| temporal (<= 2021 -> > 2021) | 0.8904 | 0.8694 | 0.8768 | 0.9644 |

### 2.2 Per-model detail (mean over folds)

| scheme | model | recall | precision | f1 | roc_auc | false_negative_rate | folds | n_test | auc_gap_vs_random |
|---|---|---|---|---|---|---|---|---|---|
| random | Logistic Regression | 0.9296 | 0.7995 | 0.8596 | 0.9604 | 0.0704 | 1 | 3360 | 0.0000 |
| random | Random Forest | 0.8294 | 0.9154 | 0.8703 | 0.9642 | 0.1706 | 1 | 3360 | 0.0000 |
| random | XGBoost | 0.8576 | 0.9432 | 0.8984 | 0.9622 | 0.1424 | 1 | 3360 | 0.0000 |
| state | Logistic Regression | 0.8357 | 0.8238 | 0.8052 | 0.9614 | 0.1643 | 5 | 16800 | -0.0010 |
| state | Random Forest | 0.8543 | 0.8965 | 0.8732 | 0.9623 | 0.1457 | 5 | 16800 | 0.0018 |
| state | XGBoost | 0.8751 | 0.9289 | 0.9001 | 0.9654 | 0.1249 | 5 | 16800 | -0.0032 |
| station | Logistic Regression | 0.9310 | 0.7803 | 0.8486 | 0.9599 | 0.0690 | 5 | 16800 | 0.0005 |
| station | Random Forest | 0.8507 | 0.8995 | 0.8741 | 0.9582 | 0.1493 | 5 | 16800 | 0.0059 |
| station | XGBoost | 0.8610 | 0.9385 | 0.8978 | 0.9616 | 0.1390 | 5 | 16800 | 0.0005 |
| temporal (<= 2021 -> > 2021) | Logistic Regression | 0.9366 | 0.7737 | 0.8474 | 0.9643 | 0.0634 | 1 | 5040 | -0.0039 |
| temporal (<= 2021 -> > 2021) | Random Forest | 0.8614 | 0.8891 | 0.8751 | 0.9646 | 0.1386 | 1 | 5040 | -0.0005 |
| temporal (<= 2021 -> > 2021) | XGBoost | 0.8733 | 0.9453 | 0.9079 | 0.9643 | 0.1267 | 1 | 5040 | -0.0022 |

## 3. The optimism gap

`auc_gap_vs_random` = random-split ROC-AUC minus the scheme's ROC-AUC.
A positive gap is performance that only existed because the model had already
seen the station or the year.

| scheme | mean_auc_gap_vs_random |
|---|---|
| station | 0.0023 |
| random | 0.0000 |
| state | -0.0008 |
| temporal (<= 2021 -> > 2021) | -0.0022 |

- Random-split mean ROC-AUC: **0.962**
- Weakest scheme: **station** at ROC-AUC **0.960**
- Largest gap: **station** (+0.002 AUC vs random)

**Interpretation — and it is not the comfortable one.** All three harderschemes land within 0.002 AUC of the random split, so the rankingdoes not move at all. That is a property of *this data*, not a success of theprotocol: the simulator draws every station and every year from the samegenerative process, and terrain, slope, elevation, latitude and longitude arealready supplied as features. Almost no station- or year-specific prior is leftfor a random split to exploit, so the optimism it hides is close to zero **byconstruction**.

Two consequences, stated plainly:

1. The protocol is verified: it runs, it never shares a station or a year   between train and test, and it produces stable numbers. But this simulated   dataset **cannot** be used to estimate how large the random-split optimism is   in the real world.
2. Real data will not be this forgiving. Rainfall regimes differ by district and   by multi-year epoch, and event-catalogue coverage is uneven, so a material   drop under leave-station-out and temporal splitting is expected. That number   is what the protocol exists to measure; it needs real data to measure it.

Recall moves substantially more than AUC (see 2.2): a fixed 0.5 decisionthreshold is not scale-free, so a scheme that shifts the score distributionchanges recall even when the ranking is unchanged. The tuned F₂ threshold inthe main run exists for exactly that reason, and re-tuning it inside each foldis what a real generalisation study must do.

![Generalization](figures/21_generalization_validation.png)

## 4. Comparison with real-world validation

**Status: NOT AVAILABLE.** No real-world dataset is present in this workspace, so no real-data validation number can be reported. `data/raw/flood_risk_real.csv` does not exist; the procedure is documented in `docs/REAL_DATA_SOURCES.md` and the pipeline is ready to consume it without code changes.

| | Simulated (this report) | Real world |
|---|---|---|
| Status | measured | **not measured** |
| What the metric means | pipeline behaviour under a known generative process | would estimate actual forecast skill |
| Split schemes tested | random, station, state, temporal | same four schemes, to be run |
| Can it be quoted publicly? | **No** — always with the simulated-data caveat | Yes, once produced |

The table is deliberately asymmetric: there is no honest way to fill the right-hand
column until the merge in `docs/REAL_DATA_SOURCES.md` is executed.

## 5. Join assumptions that would govern a real run

```text
JOIN ASSUMPTIONS (state these in the report)
1. The forcing at the START of the window represents the state that the forecaster
   would have known at issue time. Averaging over the window would leak the outcome.
2. A 0.25 deg rainfall cell is treated as homogeneous. In hilly terrain this is a
   strong assumption: one cell can contain a valley and a ridge with different risk.
3. A GFD/DFO event is assumed to affect every cell inside its mapped extent, and
   no cell outside it. False negatives in the catalogue therefore become label noise.
4. Event metadata dates are day-resolution; the model's label therefore inherits up
   to +/- 12 h of temporal uncertainty on the peak.
5. Static terrain and land cover (2000/2020 epochs) are assumed constant across the
   whole study period.
6. Season-matched negatives are assumed to be true negatives. Where an unreported
   flood occurred, that row is mislabelled -- the dominant source of label noise.
```

## 6. Artefacts

| File | Content |
|---|---|
| `models/validation_generalization_raw.csv` | every fold of every scheme |
| `models/validation_generalization.csv` | per-model means + optimism gap |
| `reports/figures/21_generalization_validation.png` | chart |
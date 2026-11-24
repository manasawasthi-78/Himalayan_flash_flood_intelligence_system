# Model Comparison — Real-Data Addendum

## Real-data comparison

None. No real-data model has been trained or evaluated; real-data performance is not available.

## Existing synthetic benchmark

The table below is copied from the saved evaluation artifact. It is **synthetic benchmark data**, not flood-event evidence and not a claim of operational skill. Best saved benchmark: **SVM (RBF)**. Synthetic dataset rows: 16800.

| Candidate | F1 | ROC-AUC | PR-AUC | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| Logistic Regression | 0.8872066616199848 | 0.9609126028990309 | 0.932427033621885 | 0.8592375366568915 | 0.917057902973396 |
| Decision Tree | 0.8343283582089552 | 0.9401323618134959 | 0.8799790014539217 | 0.797432239657632 | 0.8748043818466353 |
| Random Forest | 0.8629518072289156 | 0.9623452668315007 | 0.9261056648174918 | 0.8316400580551524 | 0.8967136150234741 |
| SVM (RBF) | 0.897770945426595 | 0.9636692300480987 | 0.9416336767011156 | 0.8821752265861027 | 0.9139280125195618 |
| K-Nearest Neighbors | 0.8371428571428572 | 0.9600047506238788 | 0.921706577489611 | 0.7700394218134035 | 0.917057902973396 |
| Gradient Boosting | 0.8809704321455648 | 0.963986705154772 | 0.9375847361675776 | 0.8544117647058823 | 0.9092331768388107 |
| XGBoost | 0.8897338403041825 | 0.9611553103175383 | 0.9390064823718667 | 0.8653846153846154 | 0.9154929577464789 |

The existing case-insensitive Windows path `reports/model_comparison.md` contains the saved benchmark ranking; it is **synthetic only**. Source: `models/metrics.json`; generated 2026-11-15T14:27:22. Artifact dataset is synthetic=True.

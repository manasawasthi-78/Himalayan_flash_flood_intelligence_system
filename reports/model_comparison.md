# Model Comparison (held-out test set)

Ranking rule: `0.40*recall + 0.25*F1 + 0.25*ROC-AUC + 0.10*precision`

| rank | model | accuracy | precision | recall | f1 | roc_auc | false_negative_rate | fn |
|---|---|---|---|---|---|---|---|---|
| 1 | SVM (RBF) | 0.9604 | 0.8822 | 0.9139 | 0.8978 | 0.9637 | 0.0861 | 55 |
| 2 | XGBoost | 0.9568 | 0.8654 | 0.9155 | 0.8897 | 0.9612 | 0.0845 | 54 |
| 3 | Logistic Regression | 0.9557 | 0.8592 | 0.9171 | 0.8872 | 0.9609 | 0.0829 | 53 |
| 4 | Gradient Boosting | 0.9533 | 0.8544 | 0.9092 | 0.8810 | 0.9640 | 0.0908 | 58 |
| 5 | Random Forest | 0.9458 | 0.8316 | 0.8967 | 0.8630 | 0.9623 | 0.1033 | 66 |
| 6 | K-Nearest Neighbors | 0.9321 | 0.7700 | 0.9171 | 0.8371 | 0.9600 | 0.0829 | 53 |
| 7 | Decision Tree | 0.9339 | 0.7974 | 0.8748 | 0.8343 | 0.9401 | 0.1252 | 80 |

## Key findings

- SVM (RBF) ranks first with recall 0.914, F1 0.898 and ROC-AUC 0.964.
- Decision Tree ranks last (recall 0.875, ROC-AUC 0.940).
- Best false-negative rate: Logistic Regression (0.083); worst: Decision Tree (0.125).
- Spread in recall between best and worst model: 0.042 -- the choice of algorithm matters more than the extra tuning.
- Largest |CV AUC - test AUC| gap: 0.005, a sign of how much the estimate depends on the split.
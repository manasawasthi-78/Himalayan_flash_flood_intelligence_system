"""Flash-Flood Risk Prediction for Hilly Terrain.

A supervised binary-classification project (SIH 2026 -- SIH26192).

Modules
-------
config        : paths, column names, feature groups, feature rationale.
data_generation : physics-informed SIMULATED dataset (development only).
data_sources  : adapters + merge recipe for genuine public datasets.
preprocessing : cleaning, encoding and missing-value handling.
features      : feature engineering (sklearn-compatible transformer).
eda           : exploratory data analysis figures and statistics.
train         : model training, cross-validation, hyper-parameter tuning.
evaluate      : metrics, confusion matrix, ROC/AUC, FN and lead-time analysis.
compare       : model comparison table and charts.
predict       : saved-model inference API used by the dashboard.
explain       : feature importance, permutation importance and SHAP.
"""

from .config import (  # noqa: F401
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    TARGET,
    PROJECT_ROOT,
)

__version__ = "1.0.0"
__all__ = ["TARGET", "NUMERIC_FEATURES", "CATEGORICAL_FEATURES", "PROJECT_ROOT"]

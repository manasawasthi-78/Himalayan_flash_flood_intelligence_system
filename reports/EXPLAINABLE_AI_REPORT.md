# Explainable AI Report

## Scope

Existing feature-importance and SHAP artifacts are associated with the saved synthetic benchmark model. No real-data-trained flood model exists, so the platform provides no real-event local explanation.

## Available methods

The repository includes a saved SHAP summary and importance outputs for the synthetic pipeline. The dashboard can render them as a description of that model's behavior. Any explanation should include the model name, dataset status, input row and output threshold.

## Interpretation limits

SHAP and feature importance decompose a fitted model's output or reliance on features; they do not establish causality or hydrological mechanism. Correlated rainfall, terrain and location variables can share or distort attribution. Feature values outside training support should not be interpreted confidently.

## Future real-data requirement

After the training gate passes, regenerate global SHAP, dependence and local explanation plots from the exact real-data model and held-out event rows; retain feature schema and experiment hash; audit physical plausibility and label uncertainty. Do not reuse synthetic explanations.

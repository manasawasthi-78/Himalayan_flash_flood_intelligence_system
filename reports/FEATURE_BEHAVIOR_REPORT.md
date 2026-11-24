# Feature Behavior Report

## Existing behavior outputs

The repository contains response curves, rainfall summaries and monotonicity diagnostics generated within the existing benchmark pipeline. Their dataset status is synthetic. They are software/pipeline diagnostics, not empirical evidence about real flood physics.

## Data-backed descriptive context

Processed event tables contain rainfall, soil moisture, temperature, humidity, sampled elevation, slope, river distance and drainage-density fields. These are associated with event records and have source- and time-support limitations. The dashboard may describe distributions but should not claim causal effect.

## Physical-plausibility checks before real training

- Confirm units and temporal aggregation for each meteorological field.
- Verify terrain and river features against source resolution and cell location.
- Check monotonicity only where physically justified and avoid treating it as proof.
- Inspect high-elevation positives and snow/ice contamination against source masks.
- Compare feature dependence across independently held-out events.

No causal interpretation is supported by the current project outputs.

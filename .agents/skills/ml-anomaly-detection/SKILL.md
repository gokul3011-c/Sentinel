---
name: ml-anomaly-detection
description: "Use when training Isolation Forest, calibrating anomaly scores or measuring fraud model performance."
---

# Isolation Forest and model evaluation

Evaluate the model on later synthetic observations while preventing leakage from the future.

## Quick reference

1. Fix the seed and dataset revision. Split chronologically before fitting preprocessors. Build historical features using only prior events and check account overlap appropriate to the evaluation question.
2. Confirm score orientation in the chosen library. Select thresholds on validation data and freeze them before evaluating held-out data. Keep rule and model scores distinct.
3. With labels, report confusion counts, precision, recall, PR-AUC where defined and alerts per 1,000. Without labels, report distributions and alert volume. Record sample size and undefined metrics.

## Example

In scikit-learn IsolationForest, lower decision_function values are more abnormal. Test ordering on known synthetic extremes before mapping to a risk display.

## Common mistake

An anomaly score is not a fraud probability. Document any separate calibration and avoid invented accuracy claims.

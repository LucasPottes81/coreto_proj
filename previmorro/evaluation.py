import numpy as np
from sklearn.metrics import (
    average_precision_score, brier_score_loss, confusion_matrix, precision_score, recall_score,
)


def evaluate(y, scores, threshold):
    scores = np.asarray(scores)
    predicted = scores >= threshold
    tn, fp, fn, tp = confusion_matrix(y, predicted, labels=[0, 1]).ravel()
    bins = np.minimum((scores * 5).astype(int), 4)
    calibration = []
    for index in range(5):
        mask = bins == index
        if mask.any():
            calibration.append({
                "interval_start": index / 5, "count": int(mask.sum()),
                "mean_score": float(scores[mask].mean()),
                "observed_frequency": float(np.asarray(y)[mask].mean()),
            })
    return {
        "true_negative": int(tn), "false_positive": int(fp),
        "missed": int(fn), "detected": int(tp),
        "precision": precision_score(y, predicted, zero_division=0),
        "recall": recall_score(y, predicted, zero_division=0),
        "average_precision": average_precision_score(y, scores),
        "brier": brier_score_loss(y, scores),
        "reliability": calibration,
    }


def validation_threshold(y, scores):
    # Maximize F1 on validation. In ties, prefer the lower threshold.
    candidates = np.unique(scores)
    return float(max(candidates, key=lambda t: (
        np.sum((scores >= t) & (y == 1)) * 2 / (np.sum(scores >= t) + np.sum(y)),
        -t,
    )))


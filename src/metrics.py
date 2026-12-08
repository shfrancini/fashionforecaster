# AI-assisted implementation; see ATTRIBUTION.md.
"""Weighted forecasting metrics."""
import numpy as np


def score(records):
    actual = np.array([r["actual"] for r in records])
    pred = np.array([r["prediction"] for r in records])
    w = np.array([r["weight"] for r in records])
    return {
        "MAE": float(np.average(abs(pred - actual), weights=w)),
        "RMSE": float(np.sqrt(np.average((pred - actual) ** 2, weights=w))),
        "direction_accuracy": float(
            np.average(
                np.sign(pred - np.array([r["current"] for r in records]))
                == np.sign(actual - np.array([r["current"] for r in records])),
                weights=w,
            )
        ),
        "n_predictions": len(records),
    }

"""Chronological MSNR baseline. Only fitting requires scikit-learn."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .bars import MSNRConfig
from .features import FEATURE_COLUMNS
from .model import MSNRModel


def _fit(
    rows: pd.DataFrame, config: MSNRConfig, symbol: str, horizon: int, min_ticks: int
) -> MSNRModel:
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    if rows["label_up"].nunique() != 2:
        raise ValueError(
            "Training needs both target classes. Supply more history or change the target."
        )
    scaler = StandardScaler()
    x = scaler.fit_transform(rows[list(FEATURE_COLUMNS)])
    classifier = LogisticRegression(max_iter=1000).fit(x, rows["label_up"])
    return MSNRModel(
        symbol,
        config,
        horizon,
        min_ticks,
        tuple(scaler.mean_.tolist()),
        tuple(scaler.scale_.tolist()),
        tuple(classifier.coef_[0].tolist()),
        float(classifier.intercept_[0]),
    )


def _metrics(rows: pd.DataFrame, holdout: pd.DataFrame, predictions: pd.Series) -> dict:
    actual = holdout["label_up"]
    baseline = float(rows["label_up"].mean())
    return {
        "train_rows": len(rows),
        "test_rows": len(holdout),
        "train_positive_rate": baseline,
        "test_positive_rate": float(actual.mean()),
        "accuracy": float(((predictions >= 0.5) == actual).mean()),
        "brier": float(np.mean((predictions - actual) ** 2)),
        "baseline_brier": float(np.mean((baseline - actual) ** 2)),
    }

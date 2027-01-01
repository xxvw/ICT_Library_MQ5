"""Chronological MSNR baseline. Only fitting requires scikit-learn."""

from __future__ import annotations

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

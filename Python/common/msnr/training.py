"""Chronological MSNR baseline. Only fitting requires scikit-learn."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .bars import MSNRConfig
from .dataset import make_dataset, split_dataset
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


@dataclass
class TrainingResult:
    model: MSNRModel
    metrics: dict
    predictions: pd.DataFrame


def train(
    bars: pd.DataFrame,
    config: MSNRConfig,
    higher: pd.DataFrame | None = None,
    *,
    symbol: str,
    horizon: int = 4,
    min_ticks: int = 1,
    test_fraction: float = 0.2,
) -> TrainingResult:
    """Fit on the earlier partition only and evaluate once on the holdout."""
    data = make_dataset(bars, config, higher, horizon=horizon, min_ticks=min_ticks)
    rows, holdout = split_dataset(data, test_fraction)
    model = _fit(rows, config, symbol, horizon, min_ticks)
    scores = model.predict_proba(holdout[list(FEATURE_COLUMNS)])
    metrics = _metrics(rows, holdout, scores)
    metrics.update(
        {
            "purged_rows": len(data) - len(rows) - len(holdout),
            "train_start": rows.index[0].isoformat(),
            "last_train_target": rows["target_at"].iloc[-1].isoformat(),
            "test_start": holdout.index[0].isoformat(),
            "last_test_target": holdout["target_at"].iloc[-1].isoformat(),
        }
    )
    predictions = holdout[["target_at", "label_up"]].assign(p_up=scores)
    return TrainingResult(model, metrics, predictions)

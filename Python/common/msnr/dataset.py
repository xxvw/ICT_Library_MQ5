"""Forward targets and chronological evaluation boundaries."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .bars import MSNRConfig, check_tick, normalize
from .replay import replay_normalized


def check_target(horizon: int, min_ticks: int) -> None:
    for name, value in (("horizon", horizon), ("min_ticks", min_ticks)):
        if type(value) is not int or value < 1:
            raise ValueError(f"{name} must be a positive integer")


def forward_labels(
    closes: pd.Series, tick_size: float, horizon: int, min_ticks: int
) -> pd.DataFrame:
    """Label rises at least min_ticks over the next horizon observed bars."""
    check_target(horizon, min_ticks)
    check_tick(tick_size)
    if len(closes) <= horizon:
        raise ValueError("Too few closes for this horizon")
    if not np.isfinite(closes.to_numpy(dtype=float)).all():
        raise ValueError("Closes must be finite")
    future = closes.iloc[horizon:].to_numpy(dtype=float)
    current = closes.iloc[:-horizon].to_numpy(dtype=float)
    up = future - current + tick_size * 1e-8 >= min_ticks * tick_size
    return pd.DataFrame(
        {"target_at": closes.index[horizon:], "label_up": up.astype(int)},
        index=closes.index[:-horizon],
    )


def make_dataset(
    bars: pd.DataFrame,
    config: MSNRConfig,
    higher: pd.DataFrame | None = None,
    *,
    horizon: int = 4,
    min_ticks: int = 1,
) -> pd.DataFrame:
    """Align features and labels at each eligible primary close."""
    check_target(horizon, min_ticks)
    primary = normalize(bars, config.timeframe)
    labels = forward_labels(
        primary.set_index("as_of")["close"], config.tick_size, horizon, min_ticks
    )
    features = replay_normalized(primary, config, higher)
    if config.higher_timeframe is not None:
        features = features.loc[features["story_ready"] == 1]
    data = features.join(labels, how="inner", validate="one_to_one")
    if data.empty:
        raise ValueError(
            "No labeled rows. Supply more closed bars or shorten the horizon."
        )
    return data


def split_dataset(
    data: pd.DataFrame, test_fraction: float = 0.2
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Keep test candles completely outside the fit, including training labels."""
    if not 0 < test_fraction < 1:
        raise ValueError("test_fraction must be between zero and one")
    if not data.index.is_monotonic_increasing or not data.index.is_unique:
        raise ValueError("Expected unique chronological rows")
    if not (data["target_at"] > data.index).all():
        raise ValueError("Each label requires a later observed close")
    start = int(len(data) * (1 - test_fraction))
    test = data.iloc[start:]
    if not start or test.empty:
        raise ValueError("Too few labeled rows for a holdout")
    train = data.loc[data["target_at"] < test.index[0]]
    if train.empty:
        raise ValueError("No training rows remain after purging overlapping targets")
    return train.copy(), test.copy()

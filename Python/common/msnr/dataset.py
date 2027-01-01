"""Forward targets and chronological evaluation boundaries."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .bars import MSNRConfig, check_tick, normalize
from .replay import build_features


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
    features = build_features(primary, config, higher)
    if config.higher_timeframe is not None:
        features = features.loc[features["story_ready"] == 1]
    data = features.join(labels, how="inner", validate="one_to_one")
    if data.empty:
        raise ValueError(
            "No labeled rows. Supply more closed bars or shorten the horizon."
        )
    return data

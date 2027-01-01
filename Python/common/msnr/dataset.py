"""Forward targets and chronological evaluation boundaries."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .bars import check_tick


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

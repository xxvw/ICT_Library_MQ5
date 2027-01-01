"""Chronological replay of closed OHLC frames."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .bars import MSNRConfig, candles, normalize
from .features import feature_row
from .levels import LevelBook, pair


def build_features(bars: pd.DataFrame, config: MSNRConfig) -> pd.DataFrame:
    """Return features indexed by broker close time, starting at bar two."""
    if config.higher_timeframe is not None:
        raise ValueError("Only primary levels are available without higher candles")
    primary = normalize(bars, config.timeframe)
    if len(primary) < 2:
        raise ValueError("MSNR requires at least two closed primary candles")
    book = LevelBook(config)
    rows = []
    previous = None
    for index, bar in enumerate(candles(primary)):
        if previous is not None:
            formed = pair(previous, bar, index)
            book.update(bar, index, formed)
            rows.append(
                feature_row(
                    bar.end, bar.close, config.tick_size, book.levels, None, False
                )
            )
        previous = bar
    result = pd.DataFrame(
        rows, index=pd.DatetimeIndex(primary["as_of"].iloc[1:]), dtype=float
    )
    if not np.isfinite(result.to_numpy()).all():
        raise ValueError(
            "Nonfinite MSNR features. Check the price scale and tick size."
        )
    return result

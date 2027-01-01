"""Chronological replay of closed OHLC frames."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .bars import MSNRConfig, candles, normalize
from .features import feature_row
from .levels import LevelBook, pair
from .story import StoryTracker


def build_features(
    bars: pd.DataFrame, config: MSNRConfig, higher: pd.DataFrame | None = None
) -> pd.DataFrame:
    """Return features indexed by broker close time, starting at bar two."""
    return replay_normalized(normalize(bars, config.timeframe), config, higher)


def replay_normalized(
    primary: pd.DataFrame, config: MSNRConfig, higher: pd.DataFrame | None
) -> pd.DataFrame:
    """Replay a checked primary frame with its broker cutoffs already attached."""
    if (higher is None) != (config.higher_timeframe is None):
        raise ValueError("Supply both higher candles and higher_timeframe or neither")
    history = (
        iter(())
        if higher is None
        else candles(normalize(higher, config.higher_timeframe))
    )
    pending = next(history, None)
    tracker = StoryTracker(config)
    if len(primary) < 2:
        raise ValueError("MSNR requires at least two closed primary candles")
    book = LevelBook(config)
    rows = []
    previous = None
    for index, bar in enumerate(candles(primary)):
        while pending is not None and pending.end <= bar.end:
            tracker.higher_close(pending)
            pending = next(history, None)
        if previous is not None:
            formed = pair(previous, bar, index)
            tracker.primary_close(bar, index, formed)
            story = tracker.current()
            if story is not None and story.rejected < primary["datetime"].iat[0]:
                story = None
            book.update(bar, index, formed)
            rows.append(
                feature_row(
                    bar.end,
                    bar.close,
                    config.tick_size,
                    book.levels,
                    story,
                    tracker.count >= 3,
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

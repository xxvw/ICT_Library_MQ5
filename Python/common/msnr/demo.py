"""Synthetic broker candles for an offline, reproducible walkthrough."""

import numpy as np
import pandas as pd


def demo_bars() -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(17)
    opens = pd.date_range("2026-01-05", periods=600, freq="min")
    prices = 10000 + np.cumsum(np.r_[0, rng.integers(-8, 9, len(opens))])
    raw = (
        pd.DataFrame(
            {
                "open": prices[:-1],
                "high": np.maximum(prices[:-1], prices[1:])
                + rng.integers(0, 6, len(opens)),
                "low": np.minimum(prices[:-1], prices[1:])
                - rng.integers(0, 6, len(opens)),
                "close": prices[1:],
            },
            index=opens.rename("datetime"),
        )
        / 100
    )
    higher = raw.resample("5min").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}
    )
    return raw.reset_index(), higher.reset_index()

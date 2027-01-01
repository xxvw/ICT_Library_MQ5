"""Broker-time inputs for closed-candle MSNR replay."""

from __future__ import annotations

from datetime import timedelta

import pandas as pd

from ..data_loader import TIMEFRAME_MAP


def duration(timeframe: str) -> timedelta:
    if timeframe not in TIMEFRAME_MAP:
        raise ValueError(f"Unknown MT5 timeframe {timeframe!r}")
    if timeframe == "MN1":
        return timedelta(days=30)  # For ordering only. See closed_at.
    unit = {"M": "minutes", "H": "hours", "D": "days", "W": "weeks"}[timeframe[0]]
    return timedelta(**{unit: int(timeframe[1:])})


def closed_at(times: pd.Series, timeframe: str) -> pd.Series:
    """Match SmcBarClosedAt even when the next available bar follows a gap."""
    if timeframe == "MN1":
        return (times + pd.offsets.MonthBegin()).dt.normalize()
    return times + duration(timeframe)

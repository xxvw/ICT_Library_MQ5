"""Broker-time inputs for closed-candle MSNR replay."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from math import isfinite

import pandas as pd

from ..data_loader import TIMEFRAME_MAP, _validate_frame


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


def check_tick(tick: float) -> None:
    if (
        isinstance(tick, bool)
        or not isinstance(tick, (int, float))
        or not isfinite(tick)
        or tick <= 0
    ):
        raise ValueError("tick_size must be positive and finite")


@dataclass(frozen=True)
class MSNRConfig:
    timeframe: str
    tick_size: float
    higher_timeframe: str | None = None
    max_zone_age: int = 200
    max_records_per_concept: int = 100

    def __post_init__(self):
        check_tick(self.tick_size)
        primary = duration(self.timeframe)
        if (
            self.higher_timeframe is not None
            and duration(self.higher_timeframe) <= primary
        ):
            raise ValueError("higher_timeframe must exceed timeframe")
        for key, limit in (
            ("max_zone_age", 10000),
            ("max_records_per_concept", 100000),
        ):
            value = getattr(self, key)
            if type(value) is not int or not 1 <= value <= limit:
                raise ValueError(f"{key} must be an integer in [1, {limit}]")


@dataclass(frozen=True, slots=True)
class Bar:
    time: pd.Timestamp
    end: pd.Timestamp
    open: float
    high: float
    low: float
    close: float


def normalize(bars: pd.DataFrame, timeframe: str) -> pd.DataFrame:
    """Use sorted broker openings and compute the information cutoff."""
    frame = _validate_frame(bars)
    if frame["datetime"].dt.tz is not None:
        raise ValueError("Use timezone-naive broker timestamps")
    frame["as_of"] = closed_at(frame["datetime"], timeframe)
    if (frame["datetime"].shift(-1) < frame["as_of"]).any():
        raise ValueError(f"Overlapping {timeframe} candles")
    return frame


def candles(frame: pd.DataFrame):
    cols = ["datetime", "as_of", "open", "high", "low", "close"]
    for values in frame[cols].itertuples(index=False, name=None):
        yield Bar(*values)

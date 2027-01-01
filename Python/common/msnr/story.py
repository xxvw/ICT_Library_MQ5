"""Track higher rejections and primary pivot breaks in close order."""

from __future__ import annotations

from dataclasses import dataclass
import pandas as pd

from .bars import Bar
from .levels import Level, touches


def rejects(level: Level, bar: Bar) -> bool:
    if not touches(level, bar):
        return False
    if level.side > 0:
        return min(bar.open, bar.close) > level.upper
    return max(bar.open, bar.close) < level.lower


@dataclass(slots=True)
class Story:
    parent: Level
    rejected: pd.Timestamp
    confirmed: pd.Timestamp | None = None
    target: float = 0.0
    breakout: float = 0.0
    invalid: bool = False

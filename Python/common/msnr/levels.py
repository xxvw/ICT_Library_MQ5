"""State transitions shared by level replay and Storyline pivots."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .bars import Bar, MSNRConfig

SHAPES = ("MSNR_A", "MSNR_V", "MSNR_GAP")


@dataclass(slots=True)
class Level:
    concept: str
    side: int
    lower: float
    upper: float
    formed: pd.Timestamp
    updated: pd.Timestamp
    index: int
    state: str = "FRESH"


def pair(first: Bar, second: Bar, index: int) -> Level | None:
    if first.open == first.close or second.open == second.close:
        return None
    up = second.close > second.open
    if (first.close > first.open) == up:
        concept = "MSNR_GAP"
    else:
        concept = "MSNR_V" if up else "MSNR_A"
    lower, upper = sorted((first.close, second.open))
    return Level(concept, 1 if up else -1, lower, upper, second.end, second.end, index)


def broken(level: Level, close: float, tick: float) -> bool:
    distance = level.lower - close if level.side > 0 else close - level.upper
    return distance + tick * 1e-8 >= tick


def touches(level: Level, bar: Bar) -> bool:
    return bar.low <= level.upper and bar.high >= level.lower


def advance(level: Level, bar: Bar, tick: float) -> None:
    if broken(level, bar.close, tick):
        level.side *= -1
        level.state = "RBS" if level.side > 0 else "SBR"
    elif touches(level, bar):
        if level.state == "FRESH":
            level.state = "TESTED"
        elif level.state in ("RBS", "SBR"):
            level.state += "_RETEST"
        else:
            return
    else:
        return
    level.updated = bar.end


class LevelBook:
    """Maintain the levels visible at the latest primary candle close."""

    def __init__(self, config: MSNRConfig):
        self.config = config
        self.levels: list[Level] = []

    def update(self, bar: Bar, index: int, formed: Level | None) -> None:
        cutoff = index - self.config.max_zone_age
        self.levels = [level for level in self.levels if level.index >= cutoff]
        for level in self.levels:
            advance(level, bar, self.config.tick_size)
        if formed is not None:
            # Earlier formations expire first, so a capped level cannot reappear.
            remaining = self.config.max_records_per_concept
            for i in range(len(self.levels) - 1, -1, -1):
                if self.levels[i].concept == formed.concept:
                    remaining -= 1
                    if not remaining:
                        del self.levels[i]
                        break
            self.levels.append(formed)

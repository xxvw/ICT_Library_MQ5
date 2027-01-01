"""State transitions shared by level replay and Storyline pivots."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .bars import Bar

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

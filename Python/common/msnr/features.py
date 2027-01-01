"""Numeric feature rows shared by historical playback and EA snapshots."""

from __future__ import annotations

from collections import Counter

import pandas as pd

from .levels import SHAPES, Level
from .story import Story


def level_counts(levels: list[Level]) -> dict[str, float]:
    counts = Counter(level.concept for level in levels)
    row = {shape.lower() + "_count": counts[shape] for shape in SHAPES}
    row["support_count"] = sum(level.side > 0 for level in levels)
    row["resistance_count"] = len(levels) - row["support_count"]
    states = Counter(level.state for level in levels)
    for state in ("FRESH", "TESTED", "RBS", "SBR", "RBS_RETEST", "SBR_RETEST"):
        row[state.lower() + "_count"] = states[state]
    return row


def distance(level: Level, close: float) -> float:
    """Signed displacement from a zone, zero while inside."""
    return close - min(level.upper, max(level.lower, close))


def nearest(levels: list[Level], side: int, close: float) -> Level | None:
    # Resolve distance ties by recency, independent of JSON record order.
    return min(
        (x for x in levels if x.side == side),
        key=lambda x: (abs(distance(x, close)), -x.formed.value),
        default=None,
    )


def zone_features(
    level: Level | None, close: float, tick: float, at: pd.Timestamp
) -> dict[str, float]:
    return {
        "age_minutes": (at - level.formed).total_seconds() / 60 if level else 0,
        "since_update_minutes": (at - level.updated).total_seconds() / 60
        if level
        else 0,
        "is_a": int(bool(level and level.concept == "MSNR_A")),
        "is_v": int(bool(level and level.concept == "MSNR_V")),
        "is_gap": int(bool(level and level.concept == "MSNR_GAP")),
        "fresh": int(bool(level and level.state == "FRESH")),
        "flipped": int(bool(level and level.state.startswith(("RBS", "SBR")))),
        "retested": int(bool(level and level.state.endswith("_RETEST"))),
        "distance_ticks": distance(level, close) / tick if level else 0,
        "width_ticks": (level.upper - level.lower) / tick if level else 0,
    }


def story_features(
    story: Story | None, ready: bool, at: pd.Timestamp, close: float, tick: float
) -> dict[str, float]:
    confirmed = bool(story and story.confirmed is not None)
    return {
        "story_break_ticks": (story.breakout - story.target) * story.parent.side / tick
        if confirmed
        else 0,
        "story_target_ticks": (close - story.target) / tick if confirmed else 0,
        "story_since_break_minutes": (at - story.confirmed).total_seconds() / 60
        if confirmed
        else 0,
        "story_ready": int(ready),
        "story_direction": story.parent.side if story else 0,
        "story_pending": int(bool(story and not confirmed)),
        "story_confirmed": int(confirmed),
        "story_new_break": int(bool(story and story.confirmed == at)),
        "story_age_minutes": (at - story.rejected).total_seconds() / 60 if story else 0,
        "story_distance_ticks": distance(story.parent, close) / tick if story else 0,
    }


def feature_row(
    at: pd.Timestamp,
    close: float,
    tick: float,
    levels: list[Level],
    story: Story | None,
    story_ready: bool,
) -> dict[str, float]:
    row = level_counts(levels)
    for name, side in (("support", 1), ("resistance", -1)):
        level = nearest(levels, side, close)
        for key, value in zone_features(level, close, tick, at).items():
            row[f"{name}_{key}"] = value
    row.update(story_features(story, story_ready, at, close, tick))
    return row


# Derive the feature order from the same encoder used by both input paths.
FEATURE_COLUMNS = tuple(feature_row(pd.Timestamp(0), 0.0, 1.0, [], None, False))

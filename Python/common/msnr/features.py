"""Numeric feature rows shared by historical playback and EA snapshots."""

from __future__ import annotations

from collections import Counter

from .levels import Level, SHAPES


def level_counts(levels: list[Level]) -> dict[str, float]:
    counts = Counter(level.concept for level in levels)
    row = {shape.lower() + "_count": counts[shape] for shape in SHAPES}
    row["support_count"] = sum(level.side > 0 for level in levels)
    row["resistance_count"] = len(levels) - row["support_count"]
    states = Counter(level.state for level in levels)
    for state in ("FRESH", "TESTED", "RBS", "SBR", "RBS_RETEST", "SBR_RETEST"):
        row[state.lower() + "_count"] = states[state]
    return row

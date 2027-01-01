"""Project a validated v1 EA snapshot onto the replay feature schema."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .bars import check_tick
from .features import feature_row

from .levels import Level, SHAPES
from .story import Story

STORY = "MSNR_STORYLINE"


def cutoff(snapshot: dict) -> tuple[pd.Timestamp, bool]:
    if snapshot.get("time_basis") != "broker" or not str(
        snapshot.get("schema_version")
    ).startswith("1."):
        raise ValueError("Expected a v1 broker-time snapshot")
    if snapshot.get("status") not in ("READY", "PARTIAL") or not snapshot.get("as_of"):
        raise ValueError("Snapshot is unavailable")
    at = pd.Timestamp(snapshot["as_of"])
    if at.tz is not None or pd.isna(at):
        raise ValueError("Invalid broker timestamp")
    ready = set()
    seen = set()
    for mod in snapshot["modules"]:
        key = mod["concept"]
        if key not in (*SHAPES, STORY):
            continue
        if key in seen:
            raise ValueError(f"Duplicate module {key}")
        seen.add(key)
        if mod["status"] == "READY":
            if mod["as_of"] != snapshot["as_of"]:
                raise ValueError(f"Stale module {key}")
            ready.add(key)
    if not ready.issuperset(SHAPES):
        raise ValueError("Enable MSNR and wait for all three level modules")
    return at, STORY in ready


def zone(record: dict, at: pd.Timestamp) -> Level:
    side = {"bullish": 1, "bearish": -1}.get(record["direction"])
    formed = pd.Timestamp(record["confirmed_at"])
    updated = pd.Timestamp(record["updated_at"])
    if side is None or not formed <= updated <= at:
        raise ValueError("Invalid MSNR direction or transition time")
    if record["concept"] != STORY and record["state"] not in (
        "FRESH",
        "TESTED",
        "RBS",
        "SBR",
        "RBS_RETEST",
        "SBR_RETEST",
    ):
        raise ValueError("Unknown MSNR level state")
    return Level(
        record["concept"],
        side,
        record["lower"],
        record["upper"],
        formed,
        updated,
        0,
        record["state"],
    )


def read_story(record: dict, at: pd.Timestamp) -> Story:
    parent = zone(record, at)
    story = Story(parent, parent.formed)
    if record["state"] == "CONFIRMED":
        if parent.updated <= parent.formed:
            raise ValueError("Confirmation must follow the higher rejection")
        story.confirmed = parent.updated
        story.target = record["reference_price"]
        story.breakout = record["comparison_price"]
    elif record["state"] != "PENDING":
        raise ValueError("Unknown Storyline state")
    return story


def snapshot_features(snapshot: dict, *, close: float, tick_size: float) -> pd.Series:
    """Supply the matched primary close since the JSON contains no OHLC series."""
    check_tick(tick_size)
    if isinstance(close, bool) or not np.isfinite(close):
        raise ValueError("close must be finite")
    at, ready = cutoff(snapshot)
    levels = []
    story = None
    for record in snapshot["records"]:
        if not record["active"]:
            continue
        if record["concept"] in SHAPES:
            levels.append(zone(record, at))
        elif record["concept"] == STORY:
            if not ready or story is not None:
                raise ValueError("Unexpected Storyline record")
            story = read_story(record, at)
    row = feature_row(at, close, tick_size, levels, story, ready)
    result = pd.Series(row, dtype=float, name=at)
    if not np.isfinite(result.to_numpy()).all():
        raise ValueError("Nonfinite snapshot features")
    return result

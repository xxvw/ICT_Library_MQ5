"""Project a validated v1 EA snapshot onto the replay feature schema."""

from __future__ import annotations

import pandas as pd

from .levels import SHAPES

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

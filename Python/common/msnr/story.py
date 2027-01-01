"""Track higher rejections and primary pivot breaks in close order."""

from __future__ import annotations

from copy import copy
from dataclasses import dataclass

import pandas as pd

from .bars import Bar, MSNRConfig
from .levels import Level, broken, pair, touches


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


class StoryTracker:
    def __init__(self, config: MSNRConfig):
        self.config = config
        self.fresh: list[Level] = []
        self.stories: list[Story] = []
        self.previous: Bar | None = None
        self.count = 0
        self.pivots: dict[int, Level] = {}

    def higher_close(self, bar: Bar) -> None:
        cutoff = self.count - self.config.max_zone_age
        tick = self.config.tick_size
        self.stories = [s for s in self.stories if s.parent.index >= cutoff]
        for story in self.stories:
            if broken(story.parent, bar.close, tick):
                story.invalid = True
        fresh = []
        for level in self.fresh:
            if level.index < cutoff or broken(level, bar.close, tick):
                continue
            if rejects(level, bar):
                self.stories.append(Story(level, bar.end))
            elif not touches(level, bar):
                fresh.append(level)
        if self.previous is not None:
            level = pair(self.previous, bar, self.count)
            if level is not None and level.concept != "MSNR_GAP":
                fresh.append(level)
        self.fresh = fresh
        self.previous = bar
        self.count += 1

    def current(self) -> Story | None:
        if not self.stories:
            return None
        # Stories are appended by rejection time then by parent formation.
        latest = self.stories[-1]
        if latest.invalid:
            return None
        for other in reversed(self.stories[:-1]):
            if other.rejected != latest.rejected:
                break
            if other.parent.side != latest.parent.side:
                return None
        return latest

    def primary_close(self, bar: Bar, index: int, formed: Level | None) -> None:
        for side, pivot in list(self.pivots.items()):
            if index - pivot.index > self.config.max_zone_age:
                del self.pivots[side]
            elif broken(pivot, bar.close, self.config.tick_size):
                for story in self.stories:
                    if story.invalid or story.confirmed is not None:
                        continue
                    if story.parent.side == -side and bar.time >= story.rejected:
                        story.confirmed = bar.end
                        story.target = pivot.upper if side < 0 else pivot.lower
                        story.breakout = bar.close
                del self.pivots[side]
        if formed is not None and formed.concept != "MSNR_GAP":
            # A role flip in the level book must never flip the original pivot.
            self.pivots[formed.side] = copy(formed)

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.msnr.bars import Bar, MSNRConfig
from common.msnr.levels import pair
from common.msnr.story import StoryTracker


def candle(i, start, finish, low, high, minutes=5):
    time = pd.Timestamp("2026-01-05") + pd.Timedelta(minutes=i)
    return Bar(time, time + pd.Timedelta(minutes=minutes), start, high, low, finish)


def bullish():
    tracker = StoryTracker(MSNRConfig("M1", 0.01, "M5"))
    for bar in [
        candle(0, 108, 100, 99, 109),
        candle(5, 100, 104, 99, 105),
        candle(10, 104, 103, 100, 106),
    ]:
        tracker.higher_close(bar)
    return tracker


class StoryTests(unittest.TestCase):
    def test_pending(self):
        story = bullish().current()
        self.assertEqual(story.parent.side, 1)
        self.assertEqual(story.rejected, pd.Timestamp("2026-01-05 00:15"))
        self.assertIsNone(story.confirmed)

    def test_body_contact(self):
        t = StoryTracker(MSNRConfig("M1", 0.01, "M5"))
        for bar in [
            candle(0, 108, 100, 99, 109),
            candle(5, 100, 104, 99, 105),
            candle(10, 100, 100, 99, 102),
            candle(15, 102, 102, 99, 104),
        ]:
            t.higher_close(bar)
        self.assertIsNone(t.current())

    def test_two_sided_wick(self):
        t = StoryTracker(MSNRConfig("M1", 0.01, "M5"))
        for bar in [
            candle(0, 108, 100, 99, 108),
            candle(5, 100, 110, 100, 111),
            candle(10, 110, 105, 104, 111),
            candle(15, 105, 106, 100, 110),
        ]:
            t.higher_close(bar)
        self.assertEqual(len(t.stories), 2)
        self.assertIsNone(t.current())

    def test_invalidation(self):
        t = bullish()
        t.higher_close(candle(15, 103, 98, 97, 103))
        self.assertIsNone(t.current())

    def test_bullish_confirmation(self):
        t = bullish()
        a = candle(13, 102, 105, 102, 105, 1)
        b = candle(14, 105, 103, 102, 105, 1)
        t.primary_close(b, 1, pair(a, b, 1))
        t.primary_close(candle(15, 103, 106, 102, 107, 1), 2, None)
        story = t.current()
        self.assertEqual(story.confirmed, pd.Timestamp("2026-01-05 00:16"))
        self.assertEqual((story.target, story.breakout), (105, 106))

    def test_previously_broken(self):
        t = bullish()
        a = candle(12, 102, 105, 102, 105, 1)
        b = candle(13, 105, 103, 102, 105, 1)
        t.primary_close(b, 1, pair(a, b, 1))
        t.primary_close(candle(14, 103, 106, 102, 107, 1), 2, None)
        t.primary_close(candle(15, 106, 107, 105, 108, 1), 3, None)
        self.assertIsNone(t.current().confirmed)

    def test_newer_target(self):
        t = bullish()
        for i, top in [(1, 104), (3, 105)]:
            a = candle(10 + i, 102, top, 101, top, 1)
            b = candle(11 + i, top, 103, 102, top, 1)
            t.primary_close(b, i, pair(a, b, i))
        t.primary_close(candle(15, 103, 104.5, 102, 107, 1), 4, None)
        self.assertIsNone(t.current().confirmed)
        t.primary_close(candle(16, 104.5, 105.01, 102, 107, 1), 5, None)
        self.assertEqual(t.current().target, 105)

    def test_bearish_confirmation(self):
        t = StoryTracker(MSNRConfig("M1", 0.01, "M5"))
        for b in [
            candle(0, 100, 110, 99, 112),
            candle(5, 110, 106, 105, 111),
            candle(10, 106, 107, 104, 110),
        ]:
            t.higher_close(b)
        a = candle(13, 108, 105, 105, 109, 1)
        b = candle(14, 105, 107, 105, 108, 1)
        t.primary_close(b, 1, pair(a, b, 1))
        t.primary_close(candle(15, 107, 104, 103, 108, 1), 2, None)
        self.assertEqual(t.current().parent.side, -1)
        self.assertEqual((t.current().target, t.current().breakout), (105, 104))

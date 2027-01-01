import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.msnr.bars import Bar, MSNRConfig, closed_at, normalize
from common.msnr.levels import LevelBook, advance, pair


class BarTests(unittest.TestCase):
    def test_broker_close(self):
        times = pd.Series(pd.to_datetime(["2024-02-01", "2024-03-01"]))
        self.assertEqual(
            closed_at(times, "MN1").tolist(),
            list(pd.to_datetime(["2024-03-01", "2024-04-01"])),
        )
        self.assertEqual(
            closed_at(times, "H4").iloc[0], pd.Timestamp("2024-02-01 04:00")
        )
        self.assertEqual(closed_at(times, "W1").iloc[1], pd.Timestamp("2024-03-08"))

    def test_config_boundaries(self):
        for tick in (0, -1, True, float("inf"), float("nan")):
            with self.subTest(tick=tick), self.assertRaises(ValueError):
                MSNRConfig("M15", tick)
        for higher in ("M1", "M15", "X4"):
            with self.assertRaises(ValueError):
                MSNRConfig("M15", 0.01, higher)
        with self.assertRaises(ValueError):
            MSNRConfig("H1", 0.01, max_zone_age=0)
        with self.assertRaises(ValueError):
            MSNRConfig("H1", 0.01, max_records_per_concept=100001)

    def test_invalid_clocks(self):
        data = pd.DataFrame(
            {
                "datetime": pd.date_range("2026", periods=2, freq="min"),
                "open": 3,
                "high": 3,
                "low": 2,
                "close": 2,
            }
        )
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            normalize(data, "M5")
        data["datetime"] = data.datetime.dt.tz_localize("UTC")
        with self.assertRaisesRegex(ValueError, "broker"):
            normalize(data, "M1")


def bar(i, start, finish, low=0, high=200):
    ts = pd.Timestamp("2026-01-05") + pd.Timedelta(minutes=i)
    return Bar(ts, ts + pd.Timedelta(minutes=1), start, high, low, finish)


class LevelTests(unittest.TestCase):
    def test_opposing_bodies(self):
        for start, end, kind, side in [
            (99, 100, "MSNR_A", -1),
            (102, 103, "MSNR_V", 1),
        ]:
            level = pair(bar(0, start, 101), bar(1, 102, end), 1)
            self.assertEqual((level.concept, level.side), (kind, side))
            self.assertEqual((level.lower, level.upper), (101, 102))
            self.assertEqual(level.formed, pd.Timestamp("2026-01-05 00:02"))

    def test_gap_and_doji(self):
        for side in (1, -1):
            first = bar(0, 100 - side, 100)
            last = bar(1, 100, 100 + side)
            gap = pair(first, last, 1)
            self.assertEqual(
                (gap.concept, gap.side, gap.lower, gap.upper),
                ("MSNR_GAP", side, 100, 100),
            )
            self.assertIsNone(pair(first, bar(1, 100, 100), 1))
            self.assertIsNone(pair(bar(0, 100, 100), last, 1))

    def test_breaks_and_retests(self):
        level = pair(bar(0, 101, 100), bar(1, 100, 102), 1)
        for i, (close, state, role) in enumerate(
            [
                (99.995, "TESTED", 1),
                (99.99, "SBR", -1),
                (100, "SBR_RETEST", -1),
                (100.01, "RBS", 1),
                (100, "RBS_RETEST", 1),
            ],
            2,
        ):
            advance(level, bar(i, 100, close), 0.01)
            self.assertEqual((level.state, level.side), (state, role))
            self.assertEqual(level.updated, bar(i, 100, close).end)
        last = level.updated
        advance(level, bar(7, 100, 100), 0.01)
        self.assertEqual(level.updated, last)

    def test_lifetime(self):
        book = LevelBook(MSNRConfig("M1", 0.01, max_zone_age=1))
        b = bar(1, 101, 100)
        book.update(b, 1, pair(bar(0, 100, 101), b, 1))
        self.assertEqual(book.levels[0].state, "FRESH")
        book.update(bar(2, 100, 100, high=101), 2, None)
        self.assertEqual(book.levels[0].state, "TESTED")
        book.update(bar(3, 100, 100), 3, None)
        self.assertEqual(book.levels, [])

    def test_cap(self):
        book = LevelBook(MSNRConfig("M1", 0.01, max_records_per_concept=1))
        bars = [
            bar(i, a, b)
            for i, (a, b) in enumerate([(90, 95), (95, 91), (91, 100), (100, 92)])
        ]
        for i, b in enumerate(bars[1:], 1):
            book.update(b, i, pair(bars[i - 1], b, i))
        self.assertEqual(
            [(x.concept, x.index) for x in book.levels], [("MSNR_V", 2), ("MSNR_A", 3)]
        )

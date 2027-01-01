"""Mirror ExportMSNRFixture in tests/TestMSNR.mq5."""

import sys
import unittest
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.msnr import MSNRConfig, build_features


def frame(rows):
    data = pd.DataFrame(rows, columns=["minute", "open", "close", "low", "high"])
    data["datetime"] = pd.Timestamp("2026-01-05") + pd.to_timedelta(
        data.pop("minute"), unit="min"
    )
    return data


def fixture():
    primary = frame(
        [
            (4, 108, 100, 99, 109),
            (5, 100, 102, 99, 102),
            *((i, 102, 102, 102, 102) for i in range(6, 9)),
            (9, 102, 104, 102, 105),
            (10, 104, 103, 103, 106),
            (11, 103, 101, 100, 103),
            (12, 101, 102, 101, 102),
            (13, 102, 105, 102, 105),
            (14, 105, 103, 102, 105),
            (15, 103, 106, 102, 107),
        ]
    )
    higher = frame(
        [(0, 108, 100, 99, 109), (5, 100, 104, 99, 105), (10, 104, 103, 100, 106)]
    )
    config = MSNRConfig("M1", 0.01, "M5", max_records_per_concept=1)
    return primary, config, higher


class ReplayTests(unittest.TestCase):
    def test_fixture(self):
        result = build_features(*fixture())
        self.assertEqual(result.index.name, "as_of")
        self.assertEqual(result.story_ready.tail(3).tolist(), [0, 1, 1])
        self.assertEqual(result.story_pending.tail(3).tolist(), [0, 1, 0])
        self.assertEqual(result.story_new_break.tail(3).tolist(), [0, 0, 1])
        self.assertEqual(result.story_break_ticks.iloc[-1], 100)
        self.assertEqual(result.story_age_minutes.iloc[-1], 1)
        self.assertEqual(result.msnr_a_count.iloc[-1], 1)

    def test_primary_prefix(self):
        primary, config, higher = fixture()
        original = build_features(primary, config, higher)
        for length in (2, 8, 11):
            actual = build_features(primary.iloc[:length], config, higher)
            pd.testing.assert_frame_equal(original.iloc[: length - 1], actual)

    def test_future_higher(self):
        primary, config, higher = fixture()
        future = pd.concat([higher, frame([(15, 103, 98, 97, 103)])], ignore_index=True)
        pd.testing.assert_frame_equal(
            build_features(primary, config, higher),
            build_features(primary, config, future),
        )
        early = build_features(primary.iloc[:-2], config, higher.iloc[:2])
        self.assertFalse(early.story_ready.any())
        self.assertFalse(early.story_direction.any())

    def test_level_only(self):
        primary, config, higher = fixture()
        expected = build_features(primary, config, higher)
        saved = primary.copy()
        result = build_features(
            primary.iloc[::-1], MSNRConfig("M1", 0.01, max_records_per_concept=1)
        )
        pd.testing.assert_frame_equal(saved, primary)
        self.assertEqual(list(result), list(expected))
        cols = [c for c in expected if not c.startswith("story_")]
        pd.testing.assert_frame_equal(result[cols], expected[cols])
        self.assertFalse(result.filter(like="story_").to_numpy().any())

    def test_incomplete_inputs(self):
        primary, config, higher = fixture()
        for args in [
            (primary, config),
            (primary, MSNRConfig("M1", 0.01), higher),
            (primary.head(1), config, higher),
        ]:
            with self.assertRaises(ValueError):
                build_features(*args)

    def test_before_history(self):
        _, config, higher = fixture()
        late = frame([(16, 101, 102, 99, 103), (17, 102, 101, 100, 105)])
        last = build_features(late, config, higher).iloc[-1]
        self.assertEqual(last.story_ready, 1)
        self.assertEqual(last.story_direction, 0)

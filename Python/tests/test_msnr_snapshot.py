import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.msnr import MSNRConfig, build_features, snapshot_features


def snapshot():
    at = "2026-01-05T00:02:00"
    return {
        "schema_version": "1.0",
        "time_basis": "broker",
        "status": "PARTIAL",
        "as_of": at,
        "modules": [
            {"concept": k, "status": "READY", "as_of": at}
            for k in ("MSNR_A", "MSNR_V", "MSNR_GAP")
        ],
        "records": [
            {
                "active": True,
                "concept": "MSNR_V",
                "state": "FRESH",
                "lower": 100,
                "upper": 100,
                "confirmed_at": at,
                "updated_at": at,
                "direction": "bullish",
            }
        ],
    }


class SnapshotTests(unittest.TestCase):
    def test_v(self):
        data = pd.DataFrame(
            {
                "datetime": pd.date_range("2026-01-05", periods=2, freq="min"),
                "open": [108, 100],
                "close": [100, 102],
                "high": [109, 102],
                "low": [99, 99],
            }
        )
        expected = build_features(data, MSNRConfig("M1", 0.01)).iloc[0]
        actual = snapshot_features(snapshot(), close=102, tick_size=0.01)
        pd.testing.assert_series_equal(actual, expected)

    def test_bad_modules(self):
        for change in [
            {"status": "NOT_READY"},
            {"status": "DISABLED"},
            {"as_of": None},
        ]:
            data = snapshot()
            data["modules"][0].update(change)
            with self.assertRaises(ValueError):
                snapshot_features(data, close=102, tick_size=0.01)

    def test_future_record(self):
        data = snapshot()
        data["records"][0]["updated_at"] = "2026-01-05T00:03:00"
        with self.assertRaises(ValueError):
            snapshot_features(data, close=102, tick_size=0.01)

    def test_without_story_readiness(self):
        data = snapshot()
        data["records"][0].update(concept="MSNR_STORYLINE", state="PENDING")
        with self.assertRaisesRegex(ValueError, "Storyline"):
            snapshot_features(data, close=102, tick_size=0.01)

    def test_pending(self):
        data = snapshot()
        data["modules"].append(
            {"concept": "MSNR_STORYLINE", "status": "READY", "as_of": data["as_of"]}
        )
        data["records"][0].update(
            concept="MSNR_STORYLINE",
            state="PENDING",
            reference_price=101,
            comparison_price=102,
        )
        row = snapshot_features(data, close=102, tick_size=0.01)
        self.assertEqual(row.story_pending, 1)
        self.assertEqual(row.story_target_ticks, 0)
        self.assertEqual(row.story_break_ticks, 0)

    def test_newest_tie(self):
        data = snapshot()
        latest = data["records"][0]
        older = latest | {
            "lower": 104,
            "upper": 104,
            "confirmed_at": "2026-01-05T00:01:00",
        }
        for order in ([older, latest], [latest, older]):
            data["records"] = order
            actual = snapshot_features(data, close=102, tick_size=0.01)
            self.assertEqual(actual.support_count, 2)
            self.assertEqual(actual.support_distance_ticks, 200)
            self.assertEqual(actual.support_age_minutes, 0)

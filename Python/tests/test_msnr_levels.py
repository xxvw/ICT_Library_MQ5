import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.msnr.bars import MSNRConfig, closed_at, normalize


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
            dict(
                datetime=pd.date_range("2026", periods=2, freq="min"),
                open=3,
                high=3,
                low=2,
                close=2,
            )
        )
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            normalize(data, "M5")
        data["datetime"] = data.datetime.dt.tz_localize("UTC")
        with self.assertRaisesRegex(ValueError, "broker"):
            normalize(data, "M1")

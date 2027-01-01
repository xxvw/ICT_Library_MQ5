import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.msnr.bars import closed_at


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

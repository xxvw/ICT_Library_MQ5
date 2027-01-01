import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.msnr.dataset import forward_labels


class LabelTests(unittest.TestCase):
    def test_exact_tick_and_tail(self):
        times = pd.date_range("2026-01-05", periods=5, freq="15min")
        closes = pd.Series([100.01, 99, 100.02, 98, 100.025], index=times)
        y = forward_labels(closes, 0.01, 2, 1)
        self.assertEqual(y.label_up.tolist(), [1, 0, 0])
        self.assertEqual(list(y.index), list(times[:-2]))
        self.assertEqual(y.target_at.tolist(), list(times[2:]))

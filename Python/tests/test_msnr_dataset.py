import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.msnr import FEATURE_COLUMNS, MSNRConfig, make_dataset, split_dataset
from common.msnr.dataset import forward_labels


class LabelTests(unittest.TestCase):
    def test_exact_tick_and_tail(self):
        times = pd.date_range("2026-01-05", periods=5, freq="15min")
        closes = pd.Series([100.01, 99, 100.02, 98, 100.025], index=times)
        y = forward_labels(closes, 0.01, 2, 1)
        self.assertEqual(y.label_up.tolist(), [1, 0, 0])
        self.assertEqual(list(y.index), list(times[:-2]))
        self.assertEqual(y.target_at.tolist(), list(times[2:]))

    def test_gap(self):
        times = pd.to_datetime(["2026-01-09", "2026-01-12"])
        series = pd.Series([5, 6], index=times)
        target = forward_labels(series, 1, 1, 2)
        self.assertEqual(target.target_at.iloc[0], times[1])
        self.assertEqual(target.label_up.iloc[0], 0)
        for horizon, ticks in [(0, 1), (1, 0), (2, 1), (True, 2)]:
            with self.assertRaises(ValueError):
                forward_labels(series, 1, horizon, ticks)


def sample(count=50):
    prices = [100 + i % 5 for i in range(count + 1)]
    return pd.DataFrame(
        {
            "datetime": pd.date_range("2026-01-05", periods=count, freq="min"),
            "open": prices[:-1],
            "high": 105,
            "low": 99,
            "close": prices[1:],
        }
    )


class DatasetTests(unittest.TestCase):
    def test_alignment(self):
        raw = sample(9)
        raw["future_close"] = raw.close.shift(-1)
        data = make_dataset(raw.iloc[::-1], MSNRConfig("M1", 0.01), horizon=2)
        self.assertEqual(data.index.tolist(), raw.datetime.iloc[2:8].tolist())
        self.assertEqual(data.label_up.tolist(), [1, 0, 0, 1, 1, 1])
        self.assertEqual(list(data), [*FEATURE_COLUMNS, "target_at", "label_up"])
        self.assertEqual(len(FEATURE_COLUMNS), 41)

    def test_no_label_leakage(self):
        raw = sample(12)
        original = make_dataset(raw, MSNRConfig("M1", 1), horizon=1)
        raw.loc[11, "close"] = 99
        altered = make_dataset(raw, MSNRConfig("M1", 1), horizon=1)
        pd.testing.assert_frame_equal(
            original[list(FEATURE_COLUMNS)], altered[list(FEATURE_COLUMNS)]
        )
        self.assertNotEqual(original.label_up.iloc[-1], altered.label_up.iloc[-1])

    def test_warmup(self):
        higher = sample(4)
        higher["datetime"] = pd.date_range("2026-01-05", periods=4, freq="5min")
        config = MSNRConfig("M1", 1, "M5")
        data = make_dataset(sample(25), config, higher)
        self.assertEqual(data.index[0], pd.Timestamp("2026-01-05 00:15"))
        self.assertTrue(data.story_ready.all())
        with self.assertRaisesRegex(ValueError, "No labeled"):
            make_dataset(sample(25), config, higher.head(2))

    def test_purge(self):
        data = make_dataset(sample(25), MSNRConfig("M1", 1), horizon=4)
        train, test = split_dataset(data, test_fraction=0.25)
        self.assertEqual((len(train), len(test)), (11, 5))
        self.assertLess(train.target_at.max(), test.index.min())
        self.assertEqual(data.target_at.iloc[11], test.index.min())

    def test_unsafe_splits(self):
        data = make_dataset(sample(25), MSNRConfig("M1", 1), horizon=4)
        for frame, frac in [
            (data, 0),
            (data, 1),
            (data.iloc[::-1], 0.2),
            (data.iloc[:5], 0.4),
        ]:
            with self.assertRaises(ValueError):
                split_dataset(frame, frac)

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.msnr import FEATURE_COLUMNS, MSNRConfig, make_dataset, split_dataset, train


def history(n=120):
    changes = np.random.default_rng(42).integers(-3, 4, size=n)
    prices = np.cumsum(np.r_[100, changes])
    return pd.DataFrame(
        {
            "datetime": pd.date_range("2026-01-05", periods=n, freq="min"),
            "open": prices[:-1],
            "close": prices[1:],
            "low": np.minimum(prices[:-1], prices[1:]) - 1,
            "high": np.maximum(prices[:-1], prices[1:]) + 1,
        }
    )


class TrainingTests(unittest.TestCase):
    def test_portable_fit(self):
        raw = history()
        config = MSNRConfig("M1", 1)
        result = train(raw, config, symbol="TEST")
        rows, holdout = split_dataset(make_dataset(raw, config))
        cols = list(FEATURE_COLUMNS)
        estimator = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
        estimator.fit(rows[cols], rows.label_up)
        expected = estimator.predict_proba(holdout[cols])[:, 1]
        np.testing.assert_allclose(expected, result.predictions.p_up, rtol=1e-10)
        np.testing.assert_allclose(
            result.model.mean, rows[cols].to_numpy().mean(axis=0), rtol=1e-12
        )

    def test_holdout_isolation(self):
        data = history()
        config = MSNRConfig("M1", 1)
        before = train(data, config, symbol="TEST")
        data.loc[data.index[-1], ["close", "high"]] = [999, 999]
        after = train(data, config, symbol="TEST")
        self.assertEqual(after.model, before.model)
        self.assertEqual(after.metrics["purged_rows"], 4)
        self.assertLess(after.metrics["last_train_target"], after.metrics["test_start"])

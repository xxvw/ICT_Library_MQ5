import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.msnr import FEATURE_COLUMNS, MSNRConfig
from common.msnr.model import MSNRModel


def neutral_model():
    n = len(FEATURE_COLUMNS)
    return MSNRModel(
        "TEST", MSNRConfig("M1", 0.01), 4, 1, (0.0,) * n, (1.0,) * n, (0.0,) * n, 0.0
    )


class ModelTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "models/test.msnr.json"
        self.model = neutral_model()
        self.model.save(self.path)

    def test_round_trip(self):
        model = MSNRModel.load(self.path)
        self.assertEqual(model, self.model)
        scores = model.predict_proba(
            pd.DataFrame(0, index=[1, 3], columns=FEATURE_COLUMNS)
        )
        self.assertEqual(scores.tolist(), [0.5, 0.5])
        self.assertEqual(scores.index.tolist(), [1, 3])
        with self.assertRaises(FileExistsError):
            model.save(self.path)

    def test_invalid_artifact(self):
        raw = json.loads(self.path.read_text())
        for key, value in (
            ("format", "unknown"),
            ("columns", raw["columns"][::-1]),
            ("scale", [0] * 41),
            ("weights", [1]),
            ("intercept", np.nan),
            ("mean", None),
            ("config", {}),
            ("config", {"timeframe": "M1", "tick_size": 0.01}),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.path.write_text(json.dumps(raw | {key: value}))
                MSNRModel.load(self.path)

    def test_input_schema(self):
        x = pd.DataFrame(0, index=[0], columns=FEATURE_COLUMNS)
        for invalid in (
            x.iloc[:, ::-1],
            x.assign(label_up=1),
            x.assign(story_ready=1),
            x.assign(support_count=np.inf),
        ):
            with self.assertRaises(ValueError):
                self.model.predict_proba(invalid)

    def test_snapshot_identity(self):
        at = "2026-01-05T00:02:00"
        document = {
            "symbol": "TEST",
            "timeframe": "M1",
            "status": "READY",
            "time_basis": "broker",
            "schema_version": "1.0",
            "config": {"max_zone_age": 200, "max_records_per_concept": 100},
            "as_of": at,
            "records": [],
            "modules": [
                {"concept": name, "as_of": at, "status": "READY"}
                for name in ("MSNR_A", "MSNR_V", "MSNR_GAP")
            ],
        }
        self.assertEqual(self.model.predict_snapshot(document, close=101), 0.5)
        for change in (
            {"symbol": "OTHER"},
            {"timeframe": "M5"},
            {"config": document["config"] | {"max_zone_age": 10}},
            {"config": document["config"] | {"msnr_higher_timeframe": "H1"}},
        ):
            with self.assertRaises(ValueError):
                self.model.predict_snapshot(document | change, close=101)

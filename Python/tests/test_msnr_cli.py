import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "Python"))

from common.msnr import FEATURE_COLUMNS, MSNRModel
from common.msnr.cli import main
from common.msnr.demo import demo_bars


class CommandTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.csv = self.root / "M1.csv"
        self.higher = self.root / "M5.csv"
        raw, higher = demo_bars()
        raw.to_csv(self.csv, index=False, encoding="utf-16")
        higher.to_csv(self.higher, index=False)
        self.bars = ["--csv", self.csv, "--timeframe", "M1", "--tick-size", "0.01"]
        self.mtf = [*self.bars, "--higher-csv", self.higher, "--higher-timeframe", "M5"]
        self.model = self.root / "demo.msnr.json"

    def invoke(self, *args, success=True):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(map(str, args)))
        self.assertEqual(code, 0 if success else 1, err.getvalue())
        if success:
            return json.loads(out.getvalue())
        self.assertEqual(out.getvalue(), "")
        return err.getvalue()

    def test_features(self):
        path = self.root / "features.csv"
        result = self.invoke("features", *self.bars, "--output", path)
        self.assertEqual(result["rows"], 599)
        frame = pd.read_csv(path)
        self.assertEqual(list(frame), ["as_of", *FEATURE_COLUMNS])
        self.assertEqual(frame.iloc[0].as_of, "2026-01-05T00:02:00")

    def test_dataset(self):
        path = self.root / "dataset.csv"
        self.invoke(
            "dataset", *self.mtf, "--horizon", 3, "--min-ticks", 2, "--output", path
        )
        data = pd.read_csv(path)
        self.assertTrue(data.story_ready.all())
        self.assertTrue(data.story_pending.any())
        self.assertTrue(data.story_confirmed.any())
        self.assertEqual(data.target_at.iloc[-1], "2026-01-05T10:00:00")
        primary, _ = demo_bars()
        prices = primary.close.to_numpy()
        expected = prices[17:] - prices[14:-3] + 1e-10 >= 0.02
        self.assertEqual(data.label_up.tolist(), expected.astype(int).tolist())

    def test_train_predict(self):
        predictions = self.root / "predictions.csv"
        report = self.invoke(
            "train",
            *self.mtf,
            "--symbol",
            "TEST",
            "--model",
            self.model,
            "--predictions",
            predictions,
        )
        self.assertEqual(report["purged_rows"], 4)
        self.assertEqual(MSNRModel.load(self.model).symbol, "TEST")
        frame = pd.read_csv(predictions)
        raw, _ = demo_bars()
        raw.iloc[:-4].to_csv(self.csv, index=False)
        scored = self.invoke(
            "predict",
            "--model",
            self.model,
            "--symbol",
            "TEST",
            "--csv",
            self.csv,
            "--higher-csv",
            self.higher,
        )
        self.assertEqual(scored["as_of"], frame.as_of.iloc[-1])
        self.assertAlmostEqual(scored["p_up"], frame.p_up.iloc[-1])

    def test_snapshot(self):
        self.invoke("train", *self.bars, "--symbol", "TEST", "--model", self.model)
        data = json.loads((ROOT / "tests/fixtures/snapshot-v1.json").read_text())
        data.update(
            symbol="TEST",
            timeframe="M1",
            records=[],
            modules=[
                {
                    "concept": k,
                    "status": "READY",
                    "as_of": data["as_of"],
                    "message": "",
                    "truncated": False,
                }
                for k in ("MSNR_A", "MSNR_V", "MSNR_GAP")
            ],
        )
        source = self.root / "live.json"
        source.write_text(json.dumps(data))
        args = ["predict", "--model", self.model, "--snapshot", source]
        self.assertIn("--close", self.invoke(*args, success=False))
        result = self.invoke(*args, "--close", 100)
        self.assertEqual(result["as_of"], data["as_of"])
        self.assertTrue(0 <= result["p_up"] <= 1)
        data["schema_version"] = "2.0"
        source.write_text(json.dumps(data))
        self.assertIn(
            "schema_version", self.invoke(*args, "--close", 100, success=False)
        )

    def test_invalid_io(self):
        saved = self.csv.read_bytes()
        self.invoke("features", *self.bars, "--output", self.csv, success=False)
        self.assertEqual(self.csv.read_bytes(), saved)
        err = self.invoke(
            "dataset",
            *self.bars,
            "--higher-timeframe",
            "M5",
            "--output",
            self.root / "unwritten.csv",
            success=False,
        )
        self.assertIn("--higher-csv", err)
        self.assertFalse((self.root / "unwritten.csv").exists())

    def test_demo(self):
        dest = self.root / "offline"
        report = self.invoke("demo", "--output-dir", dest)
        self.assertTrue(report["synthetic"])
        self.assertEqual(
            {p.name for p in dest.iterdir()},
            {"M1.csv", "M5.csv", "demo.msnr.json", "holdout.csv"},
        )
        self.invoke("demo", "--output-dir", dest, success=False)

    def test_output_collision(self):
        err = self.invoke(
            "train",
            *self.bars,
            "--symbol",
            "DEMO",
            "--model",
            self.model,
            "--predictions",
            self.model,
            success=False,
        )
        self.assertIn("distinct", err)
        self.assertFalse(self.model.exists())

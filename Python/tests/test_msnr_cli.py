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

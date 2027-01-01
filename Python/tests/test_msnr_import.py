"""Check the root import path in a fresh interpreter."""

import subprocess
import sys
import unittest
from pathlib import Path


class ImportTests(unittest.TestCase):
    def test_repository_import(self):
        root = Path(__file__).resolve().parents[2]
        script = """
import sys
from Python.common import DataLoader
from Python.common.msnr import MSNRConfig, MSNRModel, build_features, train
assert DataLoader.__module__ == "Python.common.data_loader"
assert "sklearn" not in sys.modules
assert "common" not in sys.modules
"""
        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=root,
            check=False,
            text=True,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

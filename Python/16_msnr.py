"""MSNR data preparation and training entry point."""

import sys
from pathlib import Path

# Reuse the repository's standard v1 JSON reader from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.msnr.cli import main

if __name__ == "__main__":
    raise SystemExit(main())

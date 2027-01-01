"""A portable binary classifier for future MSNR close moves."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from math import isfinite
from pathlib import Path

import numpy as np
import pandas as pd

from .bars import MSNRConfig
from .dataset import check_target
from .features import FEATURE_COLUMNS
from .snapshot import snapshot_features


@dataclass(frozen=True)
class MSNRModel:
    symbol: str
    config: MSNRConfig
    horizon: int
    min_ticks: int
    mean: tuple[float, ...]
    scale: tuple[float, ...]
    weights: tuple[float, ...]
    intercept: float

    def __post_init__(self):
        check_target(self.horizon, self.min_ticks)
        if not isinstance(self.symbol, str) or not self.symbol.strip():
            raise ValueError("symbol is required")
        for vector in (self.mean, self.scale, self.weights):
            if len(vector) != len(FEATURE_COLUMNS):
                raise ValueError("Wrong number of MSNR parameters")
        for value in (*self.mean, *self.scale, *self.weights, self.intercept):
            if type(value) not in (int, float) or not isfinite(value):
                raise ValueError("Model parameters must be finite numbers")
        if min(self.scale) <= 0:
            raise ValueError("Model scales must be positive")

    def predict_proba(self, features: pd.DataFrame) -> pd.Series:
        """Return the probability of a rise of at least min_ticks at horizon."""
        if tuple(features.columns) != FEATURE_COLUMNS:
            raise ValueError("Expected the exact ordered MSNR feature columns")
        x = features.to_numpy(dtype=float)
        if not np.isfinite(x).all():
            raise ValueError("Expected finite features")
        expected = int(self.config.higher_timeframe is not None)
        if not (features["story_ready"] == expected).all():
            raise ValueError("Storyline readiness does not match the trained model")
        with np.errstate(over="ignore", invalid="ignore"):
            z = ((x - self.mean) / self.scale) @ self.weights + self.intercept
        if not np.isfinite(z).all():
            raise ValueError("Model score exceeds the supported numeric range")
        return pd.Series(
            np.exp(-np.logaddexp(0, -z)), index=features.index, name="p_up"
        )

    def save(self, path: str | Path) -> None:
        """Create a portable data-only file without replacing an existing model."""
        payload = {
            "format": "msnr-logistic-v1",
            "columns": FEATURE_COLUMNS,
            **asdict(self),
        }
        text = json.dumps(payload, indent=2, allow_nan=False) + "\n"
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8") as handle:
            handle.write(text)

    @classmethod
    def load(cls, path: str | Path) -> MSNRModel:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        if (
            not isinstance(payload, dict)
            or payload.pop("format", None) != "msnr-logistic-v1"
        ):
            raise ValueError("Unsupported MSNR model format")
        if payload.pop("columns", None) != list(FEATURE_COLUMNS):
            raise ValueError("Incompatible MSNR model columns")
        try:
            if set(payload["config"]) != {field.name for field in fields(MSNRConfig)}:
                raise ValueError("Incomplete or unknown MSNR configuration")
            payload["config"] = MSNRConfig(**payload["config"])
            for key in ("mean", "scale", "weights"):
                if not isinstance(payload[key], list):
                    raise TypeError(f"Expected an array for {key}")
                payload[key] = tuple(payload[key])
            return cls(**payload)
        except (KeyError, TypeError, OverflowError) as exc:
            raise ValueError("Invalid MSNR model fields") from exc

    def predict_snapshot(self, snapshot: dict, *, close: float) -> float:
        """Score a validated snapshot at its matching broker close."""
        if (snapshot["symbol"], snapshot["timeframe"]) != (
            self.symbol,
            self.config.timeframe,
        ):
            raise ValueError("Snapshot symbol or timeframe differs from training")
        config = snapshot["config"]
        if (
            config.get("msnr_higher_timeframe") != self.config.higher_timeframe
            or config["max_zone_age"] != self.config.max_zone_age
            or config["max_records_per_concept"] != self.config.max_records_per_concept
        ):
            raise ValueError("Snapshot MSNR settings differ from training")
        row = snapshot_features(snapshot, close=close, tick_size=self.config.tick_size)
        return float(self.predict_proba(row.to_frame().T).iloc[0])

"""A portable binary classifier for future MSNR close moves."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

from .bars import MSNRConfig
from .dataset import check_target
from .features import FEATURE_COLUMNS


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

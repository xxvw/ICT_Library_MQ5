"""Prepare MSNR data, fit a baseline or score a closed candle."""

from __future__ import annotations

import argparse
from pathlib import Path

from ..data_loader import DataLoader
from .bars import MSNRConfig


def add_bars(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--csv", type=Path, required=True, help="Closed primary OHLC CSV"
    )
    parser.add_argument(
        "--timeframe", required=True, help="Primary MT5 interval, e.g. M15"
    )
    parser.add_argument(
        "--tick-size", required=True, type=float, help="Instrument trade tick size"
    )
    parser.add_argument(
        "--higher-csv", type=Path, help="Closed higher OHLC CSV from the same symbol"
    )
    parser.add_argument("--higher-timeframe", help="Higher MT5 interval, e.g. H4")
    parser.add_argument("--max-zone-age", type=int, default=200)
    parser.add_argument("--max-records-per-concept", type=int, default=100)


def config_for(args: argparse.Namespace) -> MSNRConfig:
    return MSNRConfig(
        args.timeframe,
        args.tick_size,
        args.higher_timeframe,
        args.max_zone_age,
        args.max_records_per_concept,
    )


def read_bars(args: argparse.Namespace, config: MSNRConfig):
    if (args.higher_csv is None) != (config.higher_timeframe is None):
        raise ValueError(
            "Provide --higher-csv exactly when a higher timeframe is configured"
        )
    primary = DataLoader.load_from_csv(args.csv)
    higher = (
        DataLoader.load_from_csv(args.higher_csv)
        if args.higher_csv is not None
        else None
    )
    return primary, config, higher

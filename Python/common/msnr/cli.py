"""Prepare MSNR data, fit a baseline or score a closed candle."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from ..data_loader import DataLoader
from .bars import MSNRConfig
from .dataset import make_dataset
from .demo import demo_bars
from .model import MSNRModel
from .replay import build_features
from .training import train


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


def write_csv(frame: pd.DataFrame, output: Path):
    output.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output, mode="x", date_format="%Y-%m-%dT%H:%M:%S")


def add_target(parser: argparse.ArgumentParser):
    parser.add_argument(
        "--horizon", type=int, default=4, help="Future primary bars (default 4)"
    )
    parser.add_argument(
        "--min-ticks",
        type=int,
        default=1,
        help="Minimum rise in trade ticks (default 1)",
    )


def export_table(args: argparse.Namespace) -> dict:
    inputs = read_bars(args, config_for(args))
    if args.command == "dataset":
        frame = make_dataset(*inputs, horizon=args.horizon, min_ticks=args.min_ticks)
    else:
        frame = build_features(*inputs)
    write_csv(frame, args.output)
    return {"rows": len(frame), "output": str(args.output)}


def fit_model(args: argparse.Namespace) -> dict:
    inputs = read_bars(args, config_for(args))
    result = train(
        *inputs,
        symbol=args.symbol,
        horizon=args.horizon,
        min_ticks=args.min_ticks,
        test_fraction=args.test_fraction,
    )
    if args.predictions is not None and (
        args.predictions.resolve() == args.model.resolve() or args.predictions.exists()
    ):
        raise ValueError("Choose a new --predictions path distinct from --model")
    result.model.save(args.model)
    if args.predictions is not None:
        write_csv(result.predictions, args.predictions)
    return {
        "model": str(args.model),
        "symbol": args.symbol,
        "horizon": args.horizon,
        "min_ticks": args.min_ticks,
        **result.metrics,
    }


def predict(args: argparse.Namespace) -> dict:
    model = MSNRModel.load(args.model)
    if args.snapshot is not None:
        if args.close is None or args.higher_csv is not None or args.symbol is not None:
            raise ValueError("Use --snapshot with --close and omit CSV options")
        from examples.python.read_snapshot import load_snapshot

        snapshot = load_snapshot(args.snapshot)
        at = snapshot["as_of"]
        score = model.predict_snapshot(snapshot, close=args.close)
    else:
        if args.close is not None or args.symbol != model.symbol:
            raise ValueError("Use --csv with the matching --symbol and omit --close")
        features = build_features(*read_bars(args, model.config)).tail(1)
        at = features.index[0].isoformat()
        score = float(model.predict_proba(features).iloc[0])
    return {
        "symbol": model.symbol,
        "timeframe": model.config.timeframe,
        "as_of": at,
        "horizon": model.horizon,
        "min_ticks": model.min_ticks,
        "p_up": score,
    }


def demo(args: argparse.Namespace) -> dict:
    primary, higher = demo_bars()
    config = MSNRConfig("M1", 0.01, "M5")
    result = train(primary, config, higher, symbol="DEMO")
    folder = args.output_dir
    folder.mkdir(parents=True, exist_ok=False)
    primary.to_csv(folder / "M1.csv", index=False)
    higher.to_csv(folder / "M5.csv", index=False)
    result.model.save(folder / "demo.msnr.json")
    write_csv(result.predictions, folder / "holdout.csv")
    return {"synthetic": True, "output_dir": str(folder), **result.metrics}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    features = commands.add_parser(
        "features", help="Export 41 MSNR features per broker close"
    )
    add_bars(features)
    features.add_argument("--output", type=Path, required=True)
    features.set_defaults(run=export_table)
    dataset = commands.add_parser(
        "dataset", help="Export MSNR features, target_at and label_up"
    )
    add_bars(dataset)
    add_target(dataset)
    dataset.add_argument("--output", type=Path, required=True)
    dataset.set_defaults(run=export_table)
    fit = commands.add_parser(
        "train", help="Fit on past rows and evaluate on later closes"
    )
    add_bars(fit)
    add_target(fit)
    fit.add_argument("--symbol", required=True)
    fit.add_argument("--test-fraction", type=float, default=0.2)
    fit.add_argument(
        "--model",
        type=Path,
        required=True,
        help="New model path, e.g. data/eurusd.msnr.json",
    )
    fit.add_argument(
        "--predictions",
        type=Path,
        help="New CSV for held-out probabilities and actual labels",
    )
    fit.set_defaults(run=fit_model)
    score = commands.add_parser(
        "predict", help="Score the last completed candle with a saved model"
    )
    score.add_argument("--model", required=True, type=Path)
    source = score.add_mutually_exclusive_group(required=True)
    source.add_argument("--csv", type=Path)
    source.add_argument(
        "--snapshot", type=Path, help="Validated v1 JSON from the MSNR export EA"
    )
    score.add_argument("--close", type=float, help="Primary close at snapshot as_of")
    score.add_argument("--symbol", help="Symbol of the CSV inputs")
    score.add_argument("--higher-csv", type=Path)
    score.set_defaults(run=predict)
    example = commands.add_parser(
        "demo", help="Train on synthetic M1/M5 data without an MT5 terminal"
    )
    example.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="New directory for CSVs and model",
    )
    example.set_defaults(run=demo)
    args = parser.parse_args(argv)
    try:
        report = args.run(args)
        print(json.dumps(report, allow_nan=False))
        return 0
    except (ValueError, OSError, ImportError, OverflowError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

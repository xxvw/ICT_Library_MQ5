# MSNR features and training in Python

[Detector rules](MSNR.md) · [Python setup](QUICKSTART.md#python-data-and-training)

## Try it without MT5

Run these commands from the repository root in a Python 3.11+ virtual environment. Choose a new output directory each time.

```sh
python -m pip install -r Python/requirements-msnr.txt
python Python/16_msnr.py demo --output-dir data/msnr-demo
python Python/16_msnr.py predict --model data/msnr-demo/demo.msnr.json --symbol DEMO --csv data/msnr-demo/M1.csv --higher-csv data/msnr-demo/M5.csv
```

The demo generates 600 synthetic M1 candles, aggregates them to M5, fits a model and writes `M1.csv`, `M5.csv`, `demo.msnr.json` and `holdout.csv`. The last file pairs each evaluation close with the outcome time, label and predicted probability. Synthetic results test the pipeline and carry no evidence of trading performance.

## Prepare your data

Use [SMC_DataExport](../Scripts/SMC_DataExport.mq5) with `InpExportOHLCV` to export closed bars for one symbol. Run it once for the primary timeframe and once for the higher timeframe if you need Storyline. Use the broker's trade tick size for this instrument. The examples assume EURUSD with a tick size of `0.00001`. Replace the paths with your files.

## Replay historical candles

Install `python -m pip install -r Python/requirements-data.txt` from the repository root. Run the examples from the same directory. If your notebook runs inside `Python/`, use `common` in place of `Python.common`.

```python
from Python.common import DataLoader
from Python.common.msnr import MSNRConfig, build_features

primary = DataLoader.load_from_csv("data/EURUSD_M15.csv")
higher = DataLoader.load_from_csv("data/EURUSD_H4.csv")
config = MSNRConfig("M15", tick_size=0.00001, higher_timeframe="H4")
features = build_features(primary, config, higher)
print(features[["support_count", "story_direction", "story_new_break"]].tail())
features.to_csv("msnr_features.csv")
```

For levels alone call `build_features(primary, MSNRConfig("M15", 0.00001))`. Both inputs use `datetime` for the broker opening time and numeric `open`, `high`, `low`, `close` columns. Use completed candles from the same symbol and broker. The loader sorts the rows. Duplicate times, overlapping bars and timezone-aware datetimes are rejected. Gaps are allowed.

Each row is indexed by the primary **close** (`as_of`), starting with the second bar. Higher candles enter the calculation at their own close. A rejection at 12:00 can first be confirmed by a lower bar opening at or after 12:00. Use enough overlapping history for warmup. The defaults retain levels through 200 bars with a cap of 100 per shape. Set `max_zone_age` and `max_records_per_concept` to match your EA.

## The 41 feature columns

| Group | Interpretation |
| --- | --- |
| 11 counts | Three shapes, two current roles and six lifecycle states. Each group counts the same visible levels. |
| 10 per side | For the nearest support and resistance, age and time since update in broker minutes, A/V/GAP indicators, freshness, flip and retest flags, distance and width in ticks. |
| 10 Storyline fields | Readiness, direction, pending, confirmed, new break, age, zone distance, breakout size, displacement from the broken target and minutes since the break. |

Distances use the close minus the nearest zone edge, with zero inside a zone. Equal distances prefer the newer formation. Use `support_count` and `resistance_count` to distinguish missing sides from zero distance.

`story_ready` is zero when disabled or warming up. With ready history, direction is +1 for bullish, −1 for bearish and zero for no story. A pending direction records the higher rejection. Check `story_confirmed` for the lower break or `story_new_break` for just the confirming candle. Break measurements are zero until confirmation. `story_break_ticks` is positive in the breakout direction. `story_target_ticks` is the current close minus the broken edge in ticks.

## Read an EA snapshot

For one observation, enable MSNR in the [export EA](MSNR.md#choose-an-export-mode). From the repository root, reuse the standard reader to validate the JSON before projecting its MSNR fields.

```python
from examples.python.read_snapshot import load_snapshot
from Python.common.msnr import snapshot_features

snapshot = load_snapshot("data/EURUSD_M15.json")
row = snapshot_features(snapshot, close=1.08235, tick_size=0.00001)
print(row.name, row["story_confirmed"])
```

Replace `1.08235` with the actual primary close at the snapshot's `as_of`. The file contains pattern prices and omits OHLC history. A single snapshot yields one row. The three level modules must be ready at the same cutoff. A partial overall snapshot is usable when these modules are ready. Counts reflect any per-concept truncation. Compare replay and snapshot rows using the same symbol, interval, history window and settings.

The full local check compares all 41 features on a fresh [M1/M5 MT5 fixture](../tests/TestMSNR.mq5). Separate tests cover pending and bearish cases, retests and unchanged earlier rows when future candles arrive.

## Train on your CSVs

Use the commands from the repository root. These examples assume you copied your two exported files into `data/` and renamed them. All output paths must be new. To use just primary levels, omit both higher options.

```sh
python Python/16_msnr.py features --csv data/EURUSD_M15.csv --timeframe M15 --tick-size 0.00001 --output data/levels.csv
python Python/16_msnr.py dataset --csv data/EURUSD_M15.csv --timeframe M15 --higher-csv data/EURUSD_H4.csv --higher-timeframe H4 --tick-size 0.00001 --horizon 4 --min-ticks 5 --output data/labeled.csv
python Python/16_msnr.py train --symbol EURUSD --csv data/EURUSD_M15.csv --timeframe M15 --higher-csv data/EURUSD_H4.csv --higher-timeframe H4 --tick-size 0.00001 --horizon 4 --min-ticks 5 --test-fraction 0.2 --model data/eurusd.msnr.json --predictions data/holdout.csv
```

- `features` exports the 41 inputs and their `as_of` timestamp. `dataset` adds `target_at` and `label_up` for your own training code. `train` works directly from the original OHLC files.
- The example sets `label_up` to 1 if the close four observed primary bars later is at least five ticks above the current close. All other known outcomes are 0, including flat prices. Defaults are four bars and one tick. The target measures the endpoint. An intrabar high cannot trigger it.
- Labeled rows omit the unknown tail and, for Storyline, early closes without three completed higher bars. Each label uses the original primary sequence. Gaps in observed time can lengthen the horizon.
- The latest 20% of eligible rows form the default holdout. Training removes rows whose target lands on or after its first close. Only the earlier remaining rows fit the scaler and logistic regression. Both classes must occur in training. The saved model keeps this fit.
- The JSON report includes sample counts and boundaries, positive rates, accuracy at 0.5 and mean squared probability error (`brier`). Compare with `baseline_brier`, which assigns the training positive rate to every evaluation row. Lower error is better. Keep a separate unseen period for final testing if you tune settings on these results.

## Train in a notebook

From the project root, reuse `primary`, `higher` and `config` from the replay example.

```python
from Python.common.msnr import FEATURE_COLUMNS, MSNRModel, make_dataset, split_dataset, train

data = make_dataset(primary, config, higher, horizon=4, min_ticks=5)
past, future = split_dataset(data, test_fraction=0.2)
X_train, y_train = past[list(FEATURE_COLUMNS)], past["label_up"]
X_test, y_test = future[list(FEATURE_COLUMNS)], future["label_up"]

result = train(primary, config, higher, symbol="EURUSD", horizon=4, min_ticks=5)
print(result.metrics)
print(result.predictions.tail())
result.model.save("eurusd.msnr.json")
model = MSNRModel.load("eurusd.msnr.json")
print(model.predict_proba(X_test).tail())
```

For a different estimator, fit on `X_train` and `y_train`. Select inputs by `FEATURE_COLUMNS` to keep both future fields out of the model. Fit imputation and scaling on the training rows alone.

## Score a new close

From the repository root, use either the updated CSV histories or an [EA snapshot](#read-an-ea-snapshot) from that close. Supply the exact stored symbol for CSV input. Check your file intervals manually because the OHLC files carry no symbol or timeframe metadata.

```sh
python Python/16_msnr.py predict --model data/eurusd.msnr.json --symbol EURUSD --csv data/EURUSD_M15.csv --higher-csv data/EURUSD_H4.csv
python Python/16_msnr.py predict --model data/eurusd.msnr.json --snapshot data/EURUSD_M15.json --close 1.08235
```

Replace the second command's close with the actual price at `as_of`. Snapshot mode checks the symbol, primary and higher timeframes, zone age and record cap. Storyline models require a ready Storyline module even if it has no current record. The CLI prints the estimated probability `p_up` together with its timestamp, symbol, timeframe and target definition. In Python use `model.predict_snapshot(snapshot, close=1.08235)` with the validated snapshot and matching price.

The `msnr-logistic-v1` JSON file stores the target, detector settings, ordered input names, means, scales, weights and intercept. For another language, standardize each ordered input with `(x - mean) / scale`, multiply by its weight, sum, add the intercept and apply the logistic sigmoid. The positive class is `label_up = 1`. Python inference uses the data dependencies only. No terminal, model conversion or order execution is involved.

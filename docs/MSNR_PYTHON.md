# MSNR features in Python

[Detector rules](MSNR.md) · [Python setup](QUICKSTART.md#python-data-and-training)

Use [SMC_DataExport](../Scripts/SMC_DataExport.mq5) with `InpExportOHLCV` to export closed bars for one symbol. Run it once for the primary timeframe and once for the higher timeframe if you need Storyline. Use the broker's trade tick size for this instrument. The examples assume EURUSD with a tick size of `0.00001`. Replace the paths with your files.

## Replay historical candles

Install `python -m pip install -r Python/requirements-data.txt` from the repository root. Start Python inside `Python/`.

```python
from common import DataLoader
from common.msnr import MSNRConfig, build_features

primary = DataLoader.load_from_csv("EURUSD_M15.csv")
higher = DataLoader.load_from_csv("EURUSD_H4.csv")
config = MSNRConfig("M15", tick_size=0.00001, higher_timeframe="H4")
features = build_features(primary, config, higher)
print(features[["support_count", "story_direction", "story_new_break"]].tail())
features.to_csv("msnr_features.csv")
```

For levels alone call `build_features(primary, MSNRConfig("M15", 0.00001))`. Both inputs use `datetime` for the broker opening time and numeric `open`, `high`, `low`, `close` columns. Use completed candles from the same symbol and broker. The loader sorts the rows. Duplicate times, overlapping bars and timezone-aware datetimes are rejected. Gaps are allowed.

Each row is indexed by the primary **close** (`as_of`), starting with the second bar. Higher candles enter the calculation at their own close. A rejection at 12:00 can first be confirmed by a lower bar opening at or after 12:00. Use enough overlapping history for warmup. The defaults retain levels through 200 bars with a cap of 100 per shape. Set `max_zone_age` and `max_records_per_concept` to match your EA.

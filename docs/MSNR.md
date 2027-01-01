# MSNR 2.0 for EAs and JSON

[Quick start](QUICKSTART.md) · [Snapshot API](SNAPSHOT_API.md) · [JSON contract](DATA_CONTRACT.md)

This library implements Malaysian Support and Resistance (MSNR) as deterministic closed-candle rules. The [A, V and GAP overview](https://note.com/calm_panda9078/n/n3a4d65b03b1f) and [two-timeframe Storyline description](https://www.mql5.com/en/market/product/199519) provide background. The exact thresholds, tie handling and time limits below are project choices. A detection does not place orders or affect the legacy Confluence score.

## Choose an export mode

Attach [SMC_Snapshot_Export](../Experts/SMC_Snapshot_Export.mq5) to an M15 chart with synchronized broker history. Keep `InpTimeframe` at `PERIOD_CURRENT` to use M15.

| Desired output | `InpEnableMSNR` | `InpMSNRHigher` |
| --- | --- | --- |
| Existing export | false | `PERIOD_CURRENT` |
| M15 levels only | true | `PERIOD_CURRENT` |
| M15 levels and H4 Storyline | either | `PERIOD_H4` |

The higher timeframe must exceed the primary timeframe. Use a separate `InpFolder` for a second exporter on the same symbol and primary timeframe. To inspect an export with the bundled reader, run this from the repository root, replacing the path with your file.

```sh
python3 examples/python/read_snapshot.py "/path/to/SMC_Export/EURUSD_M15.json" --concept MSNR_STORYLINE
```

## Levels and contact

The first close and the second open define the inclusive bounds. Equal prices produce a line. Both bodies must be nonzero. Wicks play no part in setting the price. `source_time` identifies the first candle and `confirmed_at` is the second candle's close. `reference_price` and `comparison_price` preserve the two original prices in that order.

| First body | Second body | Concept | Initial role |
| --- | --- | --- | --- |
| Up | Down | `MSNR_A` | Resistance |
| Down | Up | `MSNR_V` | Support |
| Up | Up | `MSNR_GAP` | Support |
| Down | Down | `MSNR_GAP` | Resistance |

GAP describes adjacent bodies moving in the same direction. It requires no price jump. Each level starts `FRESH`. Only later candles can update it.

- The first overlap of the candle range and the level makes it `TESTED`. Equality counts as contact.
- A close at least one tick above resistance changes it to support (`RBS`). A close at least one tick below support changes it to resistance (`SBR`). A break takes precedence over contact on the same candle.
- The first later overlap sets `RBS_RETEST` or `SBR_RETEST`. Another break can reverse the role again. The concept and ID stay fixed. Direction follows the current role, bullish for support and bearish for resistance.
- `updated_at` advances only on a transition. Levels remain available through `maxZoneAge` candles after formation (default 200), then leave the output. The per-concept cap keeps the newest formations, regardless of retest time.

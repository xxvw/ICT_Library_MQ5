# MSNR 2.0 for EAs and JSON

[Quick start](QUICKSTART.md) · [Python features](MSNR_PYTHON.md) · [Snapshot API](SNAPSHOT_API.md) · [JSON contract](DATA_CONTRACT.md)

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

## Storyline

The primary timeframe plays the lower role. The detector publishes at most one current `MSNR_STORYLINE` per configured pair.

1. Look for the first touch of a fresh higher A or V. At support the wick must reach the level and both open and close must be above the upper edge. At resistance both must be below the lower edge. A body touch consumes freshness. A prior break also disqualifies the level. GAP and flipped levels cannot start a story.
2. Use the most recent rejection. If the same candle rejects both sides, publish no direction. For several levels on the same side use the newest formation. A new rejection replaces an older story.
3. Publish `PENDING` at that higher close. For a bullish story track the latest primary A, for a bearish story the latest primary V. A newer matching pivot replaces the previous target. Ignore expired pivots and never reuse a break that already happened.
4. Require a primary bar **opening at or after** the rejection close to close at least one tick through the target. Change the same record to `CONFIRMED`. A simultaneous close or wick alone cannot confirm.
5. A later higher close one tick through the rejected level removes the story. An opposing rejection on that candle can start another one.

`source_time` is the higher rejection candle's opening time. `confirmed_at` marks when the rejection became known. **Check `state` before using the direction.** For `CONFIRMED`, `updated_at` identifies the primary breakout close. The bounds describe the rejected level. `reference_price` and `comparison_price` give the broken target edge and breakout close. `related_ids` lists the higher level followed by the broken primary level once confirmed. The parent can be outside the exported records.

For example, an H4 V at 100 first touched by a wick with a body above 100 closes at 12:00. The story is pending. If the latest intact M15 A is 105 and the tick is 0.01, an M15 candle opening at 12:00 and closing at 105.01 confirms at 12:15. An M15 close at 12:00 cannot confirm that rejection.

The higher level and primary pivot use `maxZoneAge` in their respective candles. The rejection close must lie within the supplied primary history, including warmup. The manager checks a synchronized higher series and discards the forming bar. At least three closed higher bars are required. Missing history leaves Storyline `NOT_READY` while primary levels can be `READY`. A ready module with no record has no current story.

## MQL5 integration

```cpp
#include <SMC/SmcManager.mqh>

CSmcManager smc;

int OnInit()
{
   SmcConfig config;
   config.SetDefaults();
   config.msnrHigherTimeframe = PERIOD_H4;
   return smc.Init(_Symbol, PERIOD_M15, config) ? INIT_SUCCEEDED : INIT_FAILED;
}

void OnTick()
{
   static datetime lastBar = 0;
   datetime bar = iTime(_Symbol, PERIOD_M15, 1);
   if(bar <= 0 || bar == lastBar) return;
   smc.Update();
   SmcSnapshot snapshot;
   if(!smc.GetSnapshot(snapshot) || snapshot.status == SMC_STATUS_ERROR ||
      !snapshot.IsReady(MSNR_STORYLINE)) return;
   lastBar = bar;
   SmcRecord story;
   if(snapshot.Latest(MSNR_STORYLINE, story) && story.state == "CONFIRMED" &&
      story.updatedAt == snapshot.asOf)
      Print(story.id, " ", SmcDirectionName(story.direction));
}

void OnDeinit(const int reason) { smc.Clean(); }
```

For primary levels alone set `config.enableMSNR = true` and leave `msnrHigherTimeframe` at its default. After an update, `smc.GetLatest(MSNR_V, level)` retrieves one ready result without copying the snapshot.

For deterministic replay include `<SMC/Core/IctEngine.mqh>`. `SmcEvaluateWithHigher` accepts the arguments of `SmcEvaluateICT` with a chronological higher rates array inserted after `companion`. Supply primary closed bars including warmup and synchronized higher history through the same watermark. Later higher candles are ignored. The original entry point supplies no higher history. See the [synthetic M5 and M1 fixture](../tests/TestMSNR.mq5) for a complete call.

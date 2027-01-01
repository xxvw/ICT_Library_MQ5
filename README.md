# SMC/ICT Library for MetaTrader 5

[English](README.md) · [日本語](README.ja.md) · [简体中文](README.zh-CN.md) · [Español](README.es.md)

An MIT-licensed MQL5 library for detecting and retrieving Smart Money Concepts (SMC) and Inner Circle Trader (ICT) patterns in MT5. Use typed snapshots inside an EA or read the same results as JSON from Python, TypeScript, C#, Go, Java, or Rust.

Detection uses closed candles and broker time. Numerical rules are explicit, configurable project definitions; see [detection rules](docs/ICT_RULES.md).

## What is included

| Area | Capabilities |
| --- | --- |
| Structure and zones | Confirmed swings, BOS, CHoCH, order blocks, FVG, breaker blocks, liquidity, premium/discount, OTE, and sessions |
| Additional ICT patterns | Displacement, MSS, IFVG, BPR, previous-day/week and completed-session highs/lows, broker daily/weekly opening gaps, SMT divergence, and Power of Three |
| [MSNR 2.0](docs/MSNR.md) | A, V and GAP levels, freshness, role reversals, retests and two-timeframe Storyline |
| Data access | `SmcConfig`, `SmcSnapshot`, per-concept readiness, stable record IDs, lifecycle states, UTF-8 JSON, and existing CSV export |
| Examples | A snapshot-export EA that places no orders; six external-language JSON readers; existing visualizer and sample trading EA |
| Optional analysis | Currency strength, historical-volatility analysis, Python training scripts, and ONNX utilities |

## Start in MT5

1. In MT5, choose **File → Open Data Folder**.
2. Copy `Include/SMC/` into `MQL5/Include/SMC/` and `Experts/SMC_Snapshot_Export.mq5` into `MQL5/Experts/`.
3. Compile the export EA in MetaEditor, attach it to a chart, and inspect its Experts log. It exports a new snapshot when a candle closes without placing trades.
4. Read the JSON file in MT5's shared `Terminal/Common/Files/` directory with one of the examples below.

### MSNR 2.0

| Output on M15 | `SMC_Snapshot_Export` | `SmcConfig` |
| --- | --- | --- |
| A, V and GAP levels only | `InpEnableMSNR = true` | `config.enableMSNR = true;` |
| Levels and H4 Storyline | `InpMSNRHigher = PERIOD_H4` | `config.msnrHigherTimeframe = PERIOD_H4;` |

MSNR is off by default. Choose one row and use the column for your integration. In a custom EA, apply the setting after `config.SetDefaults()` and before `smc.Init()`. The higher timeframe must exceed the primary timeframe. [See the rules and EA example](docs/MSNR.md).

For EURUSD on M15, the default output is `Terminal/Common/Files/SMC_Export/EURUSD_M15.json`. Filter the reader with `--concept MSNR_STORYLINE`. A `PENDING` record marks the H4 rejection. Only `CONFIRMED` means a later M15 close broke the target level.

### Train an MSNR model in Python

Try the complete workflow from the repository root without MT5. The demo generates synthetic M1 and M5 candles, trains a logistic regression on 41 features and saves a JSON model and held-out predictions. Use a new directory for each run.

```sh
python -m pip install -r Python/requirements-msnr.txt
python Python/16_msnr.py demo --output-dir data/msnr-demo
python Python/16_msnr.py predict --model data/msnr-demo/demo.msnr.json --symbol DEMO --csv data/msnr-demo/M1.csv --higher-csv data/msnr-demo/M5.csv
```

By default, `p_up` estimates whether the close four bars later will be at least one tick higher. For your own data, use `features` or `dataset` to export CSVs, `train` to fit on closed bars and `predict` to score a CSV or an EA snapshot with its matching close. See the [Python API, target settings and time-based evaluation](docs/MSNR_PYTHON.md).

### MQL5 example with default settings

For MQL5 integration, initialize a configuration and check both update success and snapshot status:

```cpp
#include <SMC/SmcManager.mqh>

CSmcManager smc;

int OnInit()
{
   SmcConfig config;
   config.SetDefaults();
   return smc.Init(_Symbol, _Period, config) ? INIT_SUCCEEDED : INIT_FAILED;
}

void OnTick()
{
   if(!smc.Update())
      return; // Read GetStatus()/GetSnapshot() for unavailable-module details.

   SmcSnapshot snapshot;
   if(!smc.GetSnapshot(snapshot) || snapshot.status != SMC_STATUS_READY)
      return;

   for(int i = 0; i < ArraySize(snapshot.records); i++)
      if(snapshot.records[i].concept == ICT_IFVG)
         Print(snapshot.records[i].id, " ", snapshot.records[i].state);
}

void OnDeinit(const int reason) { smc.Clean(); }
```

The existing `Init()`, `Update()`, `Clean()`, and getter interfaces remain available. See the [quick start](docs/QUICKSTART.md), [snapshot API](docs/SNAPSHOT_API.md), and [compatibility notes](docs/SNAPSHOT_API.md#compatibility).

## Read results in another language

Each example accepts a snapshot path and optional `--concept IFVG --direction bearish` filters. The readers share a fixture and expected output; detection stays in MQL5.

| Language | Setup and run instructions |
| --- | --- |
| Python | [examples/python](examples/python/README.md) |
| TypeScript | [examples/typescript](examples/typescript/README.md) |
| C# | [examples/csharp](examples/csharp/README.md) |
| Go | [examples/go](examples/go/README.md) |
| Java | [examples/java](examples/java/README.md) |
| Rust | [examples/rust](examples/rust/README.md) |

The [data contract](docs/DATA_CONTRACT.md) and [JSON Schema](schemas/snapshot.schema.json) define versioning, timestamps, statuses, and record fields. Broker timestamps have no UTC suffix. Missing history is reported separately from a successful evaluation with no matches.

## Documentation and development

- [Documentation index](docs/README.md), including retained Japanese reference guides.
- [MQL5 core architecture](docs/MQL5_CORE.md).
- [Detection rules and defaults](docs/ICT_RULES.md).
- [Local validation and development](docs/DEVELOPMENT.md).
- [Contributing](CONTRIBUTING.md), [code of conduct](CODE_OF_CONDUCT.md), [security reporting](SECURITY.md), and [changes](CHANGELOG.md).

All changes go through small PRs to `main`. After local validation, use **Rebase and merge** to preserve individual commits. Commit one completed unit, validate it, and push it before starting another. CI runs locally; GitHub hosted and self-hosted runners are not required.

```sh
python -m pip install -r requirements-dev.txt
python tools/setup_hooks.py
python tools/check_all.py
```

Default checks use all six reader toolchains and leave MT5 closed. Run `--profile full` on a separate test desktop for MetaEditor compilation and MT5 execution. See the [development guide](docs/DEVELOPMENT.md).

Python CSV processing, terminal connectivity, and ML training have separate dependency sets. See [quick start: Python](docs/QUICKSTART.md#python-data-and-training).

## License

[MIT](LICENSE). The library and examples support research and software development. Pattern detections are data, and do not establish profitability. The existing `SMC_Sample_EA.mq5` can place orders; use `SMC_Snapshot_Export.mq5` for data-only integration.

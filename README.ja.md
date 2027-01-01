# MetaTrader 5向け SMC/ICTライブラリ

[English](README.md) · [日本語](README.ja.md) · [简体中文](README.zh-CN.md) · [Español](README.es.md)

MT5でSmart Money Concepts（SMC）とInner Circle Trader（ICT）のパターンを検出・取得する、MITライセンスのMQL5ライブラリです。EA内で型付きスナップショットを取得でき、同じ結果をJSONとしてPython、TypeScript、C#、Go、Java、Rustから読み取れます。

検出には確定足とブローカー時間を使用します。数値による判定条件は、このプロジェクトで定義した変更可能なルールです。[検出ルール（英語）](docs/ICT_RULES.md)を参照してください。翻訳に差異がある場合は英語版を正とします。

## 含まれる機能

| 分野 | 機能 |
| --- | --- |
| 構造とゾーン | 確定スイング、BOS、CHoCH、Order Block、FVG、Breaker Block、Liquidity、Premium/Discount、OTE、セッション |
| 追加のICTパターン | Displacement、MSS、IFVG、BPR、前日・前週・完了セッションの高安、ブローカー基準の日次・週次始値ギャップ、SMT Divergence、Power of Three |
| [MSNR 2.0](docs/MSNR.md) | A・V・GAPの鮮度、役割転換、再テスト、2つの時間足を使ったStoryline |
| データ取得 | `SmcConfig`、`SmcSnapshot`、概念ごとの取得状態、安定したレコードID、ライフサイクル状態、UTF-8 JSON、既存CSV出力 |
| サンプル | 発注しないスナップショット出力EA、6言語のJSON読み取りコード、既存のVisualizerと売買サンプルEA |
| オプション分析 | 通貨強弱、ヒストリカルボラティリティ、Python学習スクリプト、ONNXユーティリティ |

## MT5で使い始める

1. MT5で **ファイル → データフォルダを開く** を選びます。
2. `Include/SMC/`を`MQL5/Include/SMC/`に、`Experts/SMC_Snapshot_Export.mq5`を`MQL5/Experts/`にコピーします。
3. MetaEditorで出力EAをコンパイルし、チャートに適用してエキスパートログを確認します。このEAは足の確定後にスナップショットを出力し、発注しません。
4. MT5の共有ディレクトリ`Terminal/Common/Files/`に出力されたJSONを、下記のサンプルで読み取ります。

### MSNR 2.0

| 15分足で取得する内容 | `SMC_Snapshot_Export` | `SmcConfig` |
| --- | --- | --- |
| A・V・GAPの水平線のみ | `InpEnableMSNR = true` | `config.enableMSNR = true;` |
| 水平線と4時間足のStoryline | `InpMSNRHigher = PERIOD_H4` | `config.msnrHigherTimeframe = PERIOD_H4;` |

初期設定ではMSNRは無効です。取得したい内容の行を選び、出力EAまたは自作EAの設定を使います。自作EAでは `config.SetDefaults()` と `smc.Init()` の間に設定を追加してください。上位足には分析対象より長い時間足を指定します。[判定条件とEAの実装例（英語）](docs/MSNR.md)

EURUSDの15分足の場合、既定の出力先は `Terminal/Common/Files/SMC_Export/EURUSD_M15.json` です。読み取りサンプルに `--concept MSNR_STORYLINE` を付けると、Storylineだけを表示できます。`PENDING` は4時間足で反発を検出した段階、`CONFIRMED` はその後の15分足の終値で対象の水平線を突破した段階です。

### PythonでMSNRを学習する

リポジトリ直下で次のコマンドを実行すると、MT5なしで試せます。デモでは1分足と5分足の合成データを生成し、41個の特徴量でロジスティック回帰を学習して、JSONモデルと評価期間の予測一覧を保存します。出力先には毎回新しいディレクトリを指定してください。

```sh
python -m pip install -r Python/requirements-msnr.txt
python Python/16_msnr.py demo --output-dir data/msnr-demo
python Python/16_msnr.py predict --model data/msnr-demo/demo.msnr.json --symbol DEMO --csv data/msnr-demo/M1.csv --higher-csv data/msnr-demo/M5.csv
```

初期設定の `p_up` は、4本後の終値が現在より1ティック以上高くなる推定確率です。実データでは `features` で特徴量、`dataset` で正解ラベル付きのCSVを作成できます。`train` には元の確定足CSVを、`predict` には確定足CSVまたはEAのJSONと同時刻の終値を渡します。[Python API・学習条件・時系列評価の手順（英語）](docs/MSNR_PYTHON.md) · [日本語の概要](docs/PYTHON_ML.md)

### 初期設定を使ったMQL5の例

MQL5から利用する場合は、設定を初期化し、更新の成功とスナップショットの状態を確認します。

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
      return; // 詳細はGetStatus()/GetSnapshot()で確認できます。

   SmcSnapshot snapshot;
   if(!smc.GetSnapshot(snapshot) || snapshot.status != SMC_STATUS_READY)
      return;

   for(int i = 0; i < ArraySize(snapshot.records); i++)
      if(snapshot.records[i].concept == ICT_IFVG)
         Print(snapshot.records[i].id, " ", snapshot.records[i].state);
}

void OnDeinit(const int reason) { smc.Clean(); }
```

既存の`Init()`、`Update()`、`Clean()`、getterは引き続き利用できます。[クイックスタート](docs/QUICKSTART.md)、[スナップショットAPI](docs/SNAPSHOT_API.md)、[互換性について](docs/SNAPSHOT_API.md#compatibility)は英語で提供しています。

## 他の言語から結果を読む

各サンプルはスナップショットのパスを受け取り、`--concept IFVG --direction bearish`で絞り込めます。共通fixtureと期待出力を使用し、検出処理はMQL5側で実行します。

| 言語 | セットアップ・実行手順 |
| --- | --- |
| Python | [examples/python](examples/python/README.md) |
| TypeScript | [examples/typescript](examples/typescript/README.md) |
| C# | [examples/csharp](examples/csharp/README.md) |
| Go | [examples/go](examples/go/README.md) |
| Java | [examples/java](examples/java/README.md) |
| Rust | [examples/rust](examples/rust/README.md) |

[データ仕様](docs/DATA_CONTRACT.md)と[JSON Schema](schemas/snapshot.schema.json)で、バージョン、時刻、状態、レコードのフィールドを定義しています。ブローカー時刻にはUTCの接尾辞を付けません。履歴不足と、正常に評価した結果の「該当なし」は区別されます。

## ドキュメントと開発

- [ドキュメント一覧](docs/README.md)：従来の日本語リファレンスも掲載しています。
- [MQL5中核の設計（英語）](docs/MQL5_CORE.md)。
- [検出ルールと既定値（英語）](docs/ICT_RULES.md)。
- [ローカル検証と開発手順（英語）](docs/DEVELOPMENT.md)。
- [貢献ガイド](CONTRIBUTING.md)、[行動規範](CODE_OF_CONDUCT.md)、[セキュリティ報告](SECURITY.md)、[変更履歴](CHANGELOG.md)。

変更は小さなPRに分けます。ローカル検証後に **Rebase and merge** で `main` に取り込み、個別のコミットを残します。一つの目的ごとに変更をコミットし、検証とプッシュを済ませてから次の変更に進みます。CIはローカルで実行するため、GitHubホステッドランナーやセルフホステッドランナーは不要です。

```sh
python -m pip install -r requirements-dev.txt
python tools/setup_hooks.py
python tools/check_all.py
```

通常の検証では6言語のリーダーをテストし、MT5は起動しません。MetaEditorでのコンパイルとMT5実行テストは、作業用画面とは別の環境で `--profile full` を指定したときに行います。[開発ガイド](docs/DEVELOPMENT.md)

PythonのCSV処理、MT5直接接続、ML学習の依存関係は分離しています。[Pythonの導入手順](docs/QUICKSTART.md#python-data-and-training)を参照してください。

## ライセンス

[MIT](LICENSE)。このライブラリとサンプルは研究・ソフトウェア開発を支援するものです。パターン検出はデータであり、収益性を示すものではありません。既存の`SMC_Sample_EA.mq5`は発注できます。データ取得のみの連携には`SMC_Snapshot_Export.mq5`を使用してください。

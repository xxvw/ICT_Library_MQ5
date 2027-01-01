# Development and local validation

[Documentation](README.md) · [Contributing](../CONTRIBUTING.md)

All work uses a feature branch and a PR targeting `main`. Keep each commit and PR focused on one purpose, small enough to review and reverse independently. The shared pre-push hook rejects direct pushes to `main`. Repository protection requires a PR, an up-to-date base, and `local/validation`.

Review the entire diff and resolve findings even when the required approval count is zero. After local validation passes, use [**Rebase and merge**](../CONTRIBUTING.md#merge-into-main) to preserve each commit on `main`.

## Prepare the tools

Use Python 3.11.8 or newer and install the development dependencies from the repository root:

```sh
python -m pip install -r requirements-dev.txt
python tools/setup_hooks.py
```

The default code checks use the toolchains specified in the [Python](../examples/python/README.md), [TypeScript](../examples/typescript/README.md), [C#](../examples/csharp/README.md), [Go](../examples/go/README.md), [Java](../examples/java/README.md), and [Rust](../examples/rust/README.md) sample guides. Install those dependencies locally before running PR validation. A missing compiler, runtime, package, or interrupted check is a failure, never a skipped success.

The optional `full` profile requires MetaEditor and MT5 on a dedicated test machine or isolated desktop. The tools discover native Windows installations and MT5 under Wine, including the macOS application. Use these variables for a custom installation.

| Environment variable | Value |
| --- | --- |
| `MQL5_METAEDITOR` | Host filesystem path to `MetaEditor64.exe` |
| `MQL5_INCLUDE_DIR` | MT5's standard `MQL5/Include` directory |
| `MQL5_TERMINAL` | Host filesystem path to `terminal64.exe` |
| `MQL5_DEFAULT_SYMBOLS` | Public default symbol data used by isolated runtime tests, if discovery fails |
| `MQL5_WINE` | Wine executable, for a Wine installation |
| `WINEPREFIX` | Existing MT5 Wine prefix, for a Wine installation |

Use host filesystem paths in environment overrides. Under Wine, use macOS/Linux paths rather than Wine drive paths. Compilation stages sources in a fresh directory and checks the result in that invocation's fresh MetaEditor log. An executable exit code alone cannot establish successful MQL5 compilation. Detector runtime tests execute in an isolated terminal with synthetic test inputs; the runtime tool verifies that the expected test run actually completed.

## Validate and publish a completed unit

Fetch the latest `main`, update the feature branch as necessary, review the diff, and commit the completed unit. Then validate that exact clean commit:

```sh
python tools/check_all.py
```

The default `code` profile checks Python, static MQL5 source, validation tooling and documentation links. It builds and tests the six readers against the shared JSON fixture. It never launches MetaEditor or MT5. The pre-push hook uses `fast`, which omits the readers and cannot publish a status.

For a separate runtime run, check out the same commit and fetch the same base on a dedicated test machine. Install MT5, MetaEditor, the standard MQL5 includes and all reader toolchains. Run `python tools/check_all.py --profile full` there. MetaEditor compiles the entry points and MT5 opens a temporary terminal per fixture. These windows can take focus. The full profile checks the readers against newly generated snapshots as well as the shared fixture. Publish from the checkout that ran the chosen profile.

Push the tested commit before starting the next unit, open its PR, and publish its local result:

```sh
git push -u origin HEAD
# Replace 123 with the PR number for this branch.
python tools/publish_validation.py --pr 123
```

Publication checks the report's commit SHA against the pushed PR head and checks the base. It must not copy success to another SHA. If `main` changes, fetch it, update the feature branch, rerun validation, push, and publish a new result. A failed or interrupted check cannot yield a successful `local/validation` status.

Main protection applies to administrators, requires current local validation, and disallows direct pushes, force pushes, and deletion. GitHub runs no hosted or self-hosted validation jobs: the commit status records checks performed on the maintainer's machine. Local status publication depends on the maintainer's authenticated GitHub access; it is not a remotely attested CI service.

## Internal architecture

See [MQL5 core architecture](MQL5_CORE.md) for manager ownership, history contexts, record adapters, and regression boundaries. Internal refactors preserve the existing initialization, update, cleanup, and getter APIs.

## Focused diagnostics

These focused checks run without a terminal.

```sh
python tools/check_python.py
python tools/check_mql5_static.py
python tools/check_examples.py
```

Run the complete `code` or `full` profile before publication. The status identifies the profile that passed. A code report makes no claim about MT5 execution.

Add deterministic detector tests for threshold boundaries, confirmation timing, unavailable history, repeated updates, lifecycle progression, calendar transitions, SMT timestamp gaps, and Power of Three transitions when those behaviors change. External readers should preserve the common fixture output and reject invalid/unsupported snapshots. Treat fixture timestamps as broker time.

Do not commit generated models, compiled binaries, terminal account data, credentials, or validation logs. Keep English documentation authoritative and preserve the translated README links when public behavior changes.

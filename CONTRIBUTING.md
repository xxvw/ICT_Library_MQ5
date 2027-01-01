# Contributing

Use a feature branch and a pull request for every change to `main`. Keep each PR to
one purpose that can be reviewed, tested, and reverted independently. Write small
commits with English messages. Commit, validate locally, and push each completed
unit before starting the next. Review the full diff and resolve comments before
using **Rebase and merge**. Maintainers may self-review while the required
approval count is zero.

## Local setup

Python 3.11.8 or newer, Git, and GitHub CLI (`gh`) are required. Install development
dependencies separately from optional MT5 and model-training dependencies:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python tools/setup_hooks.py
```

Activate the environment or use its Python executable for the commands below.
The hook uses `.venv/bin/python`, then `python3`; set `SMC_PYTHON` to an absolute
Python executable when using another environment (including Windows).

The default `code` profile runs on a machine without MT5. The reader checks use
Node.js 22+ with npm, Go 1.22+, the .NET 10 SDK, Rust 1.82+ with Cargo and
Clippy, and JDK 21+ with Maven. Install the tools on `PATH` and prepare their
dependencies.

```sh
npm ci --prefix examples/typescript --no-audit --no-fund
dotnet restore examples/csharp/SnapshotReader.csproj
cargo fetch --manifest-path examples/rust/Cargo.toml --locked
rustup component add clippy
mvn --batch-mode -f examples/java/pom.xml dependency:go-offline
```

Only the opt-in `full` profile runs MetaEditor and MT5. Use a dedicated machine
or isolated desktop because these programs can take focus. The tools discover
the standard MT5 installation on Windows and macOS. For another
installation, set `MQL5_METAEDITOR` to its MetaEditor executable and
`MQL5_INCLUDE_DIR` to its standard `MQL5/Include` directory. Wine installations
also need `MQL5_WINE` and `WINEPREFIX`. Set `MQL5_TERMINAL` and
`MQL5_DEFAULT_SYMBOLS` if the terminal executable and public default symbol
definitions are not alongside MetaEditor. See the configuration docstrings in
[the compiler checker](tools/check_mql5_compile.py) and
[the runtime runner](tools/run_mql5_tests.py). Runtime fixtures use fresh portable
terminals without copying account configuration or enabling trading.

## Validate and publish a small PR

```sh
git fetch origin
git switch -c fix/one-purpose origin/main
# Make and review one change, then commit it.
git add path/to/changed-file
git commit -m "Describe one change"
python tools/check_all.py
git push -u origin HEAD
gh pr create --base main
python tools/publish_validation.py --pr NUMBER
```

The validator requires a clean working tree and exports the exact commit to a
temporary directory. `.validation/report.json` records its SHA, `origin/main` SHA,
profile fingerprint, commands, tool versions, and results. The default `code`
profile checks Python syntax, Ruff, Python and validation-tool tests, MQL5 source
and documentation links. It builds and tests all six readers on the shared
JSON fixture. The status explicitly identifies this as code validation only.

For a separate runtime check on an isolated desktop, run
`python tools/check_all.py --profile full`. This profile compiles every entry
point with MetaEditor, executes the synthetic fixtures in portable MT5 instances
and checks all readers against both the shared fixture and fresh MT5 exports.
The verifier checks manifest coverage, report identity, artifact freshness,
JSON Schema and checksums before consuming generated exports.

Use `python tools/check_all.py --profile fast` for iteration. This runs Python,
MQL5 static, validation-tool, and documentation checks. It does not compile MQL5,
start MT5, or build the six readers, and it cannot publish `local/validation`.

The pre-push hook rejects updates and deletions whose destination is
`refs/heads/main`, including `feature:main` refspecs. It validates every pushed
commit with the `fast` profile in an isolated archive and never publishes statuses. Missing dependencies,
failed commands, and interrupted runs cannot produce a successful report.

Status publication is a separate action after push. It refreshes `origin/main`,
requires that main is an ancestor of the PR head, and checks that local HEAD, the
validated commit, and the remote PR head all match. Every check in the selected
`code` or `full` profile must pass with the current commands and tool fingerprint.
The publisher rejects fast, incomplete, relabeled and obsolete reports. A full
report also includes exact MetaEditor and terminal binary hashes.
If main advances, update the branch and run validation again. Reports are local
maintainer attestations; GitHub credentials and the local environment must be trusted.

## Merge into `main`

Use **Rebase and merge** to keep each commit in the history of `main`. GitHub
assigns new commit IDs during the merge. Keep the validation status on the
tested PR head.

GitHub [limits rebase merges to 100 commits per PR](https://docs.github.com/en/repositories/creating-and-managing-repositories/repository-limits#rebase-limits).
Split larger changes into focused PRs. After each merge, fetch the latest
`origin/main` and base the next PR on it. Validate and publish the status for
each new PR head separately.

## Repository settings

Maintainers configure `main` protection to require a PR, the `local/validation`
status, an up-to-date branch, and resolution of review conversations. Apply these
rules to administrators; disallow direct pushes, force pushes, and branch deletion.
Set the required approving review count to zero during initial operation.
Enable **Allow rebase merging** in the repository settings. Disable both
**Allow squash merging** and **Allow merge commits**. These settings enforce
the merge policy for all contributors.

No GitHub hosted runner is required. Validation must run locally; never register a
success for skipped tools or copy a status from a different commit.

## Compatibility and documentation

Preserve existing public APIs and CSV field names. Add focused tests for changed
behavior and document new concept definitions and configuration. Keep the English
README and available translations linked. Do not include secrets, generated models,
compiled terminal files, or broker history in commits.

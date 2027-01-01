# Repository working rules

- Preserve the existing MQL5 initialization, update, cleanup, and getter APIs.
- Keep each change to one purpose and a reviewable, independently reversible scope.
- Work on a feature branch. Commit one completed unit, validate that commit locally,
  then push it before starting the next unit. Never push directly to `main`.
- Open a PR targeting `main`, review its complete diff, resolve review findings,
  and use Rebase and merge only after required local validation succeeds.
- Write small commits with English messages. Split larger changes into focused
  PRs of at most 100 commits each so GitHub can rebase them.
- Use `python tools/check_all.py` for commit validation and install the shared hooks
  with `python tools/setup_hooks.py`. Missing tools or interrupted checks are failures.
- Do not introduce GitHub hosted workflows. Publish `local/validation` with
  `python tools/publish_validation.py --pr NUMBER` only after the tested commit is pushed.
- Fetch the latest `main`, update the branch, and rerun checks if the base changes.
  Do not copy a success status or validation report to another commit.
- Use the default `code` profile for routine validation and PRs. Never start
  MetaEditor or MT5 on the user's desktop automatically. Do not launch them
  through Wine, even briefly, because they can steal focus and mouse input.
- Keep MT5 execution separate. Use `python tools/check_all.py --profile full`
  on a dedicated test machine or isolated desktop only when explicitly requested.
  Ask before starting a visible terminal on the user's desktop.
- Report the actual profile and checks run. The `code` profile includes static
  MQL5 checks and shared-fixture reader tests. It provides no evidence of
  MetaEditor compilation or MT5 detector execution.
- Keep English documentation authoritative and update translated README links.
- Never commit generated models, credentials, terminal data, or validation logs.

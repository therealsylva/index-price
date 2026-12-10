# PR-only football index worker

This runner takes an independently reconciled batch plus its completed match JSON and the restored sealed calibration archive. It calls the existing calculator and publication verifier; it does not modify the scoring methodology or fetch a sports feed itself.

## Run in shadow mode first

From a dedicated checkout of this repository, with Python 3.11+ and Node.js 22+:

```sh
python3 tools/review_worker.py \
  --batch /secure-input/batch.json \
  --matches /secure-input/matches \
  --archive-root /secure-input/calibration \
  --baseline-mode prior-matches
```

The example explicitly selects the verified prior-match comparison mode used by PR #21. Select `standard` only when that comparison mode has been approved for the input batch; select `prior-matches` when the approved calculation uses the checked-in verified comparison population. Do not infer either mode from batch size. The worker refuses an unsupported mode and logs the selection in shadow output and the review PR.

Use absolute paths outside the checkout. The batch starts at the current `main` checkpoint. Its expected match IDs must come from fixture reconciliation, not merely listing whatever data files arrived. Keep raw JSON and the archive out of GitHub. Check archive checksums at provisioning.

After a passing shadow run, pass `--open-pr` to create a draft for Viktor to review. This requires Git identity and GitHub authentication for the dedicated runner with only the repository access required to push the review branch and create PRs. Do not give the runner production DB, deployment, or VPS trading credentials. Protect `main` independently and require human review.

- The worker calculates in an isolated worktree from current `main`, verifies the draft and runs the test suite before pushing.
- The fixed `automation/index-price-review` branch is create-only. A second batch waits while a proposed update is pending. After review, delete the branch normally once its PR has been merged or closed. If push succeeded but PR creation failed, inspect the existing branch and open a draft from it instead of overwriting it.
- The existing format allows one immutable release per publication date. By default the label is the UTC cutoff date. For a non-midnight cutoff, pass `--publication-date YYYY-MM-DD` explicitly to use the next UTC date (as in PR #22: cutoff 2026-12-09 22:04 UTC, label 2026-12-10). A midnight cutoff cannot roll over. An explicit date never advances the actual coverage window, and an existing label cannot be reused. Combine complete matches within a batch; keep unresolved or unverified batches held. Per-match immutable releases need a separate reviewed format change.
- The runner never merges, deploys, or touches the market runtime or candles. After any merge, live publication remains a separate decision.

## Before unattended operation

Connect a data source authorized for automated use, prove its field coverage and identity mapping against the current FotMob-compatible batch contract, and reconcile all matches since the current checkpoint. Verify the first real batch in shadow mode. Only then wire the reconciled-batch producer and a dedicated runner schedule; alerting, execution, and access provisioning are not enabled by merging this PR alone. Never bypass the source constraints or substitute estimates for missing data.

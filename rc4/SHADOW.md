# RC4 PR-only shadow run

Run on a separate worker, not the production trading VPS. The shadow run never stages a release, opens a PR, sets live bands, deploys, or merges. It will not fetch data; use only a snapshot approved for this use and retained outside the checkout. The published release hashes prove artifact integrity, not snapshot identity or replay parity.

On a clean full checkout pinned to the approved source commit, install the RC4 requirements and first reproduce the published release:

```sh
python tools/rc4_shadow.py /private/opta-snapshot /private/rc4-baseline --through 2026-12-11
```

For a later fully completed matchday, supply all covered final fixtures after the current cutoff and through the new date. Reconcile them against an independent schedule and final-score source before mapping to exact Opta match IDs and names. Do not derive the expected ledger from the same parquet bundle. Required fields:

```csv
match_id,date,competition,home,away,home_goals,away_goals
```

```sh
python tools/rc4_shadow.py /private/new-opta-snapshot /private/rc4-candidate \
  --through YYYY-MM-DD --expected /private/expected.csv
```

The new snapshot must reproduce the current official prices and bands, markets, and summary. The later replay must account for every expected final and have full lineup and event profile coverage under the engine's criterion. Missing fixtures, fixture disagreements, partial profiles, changed market symbols or pair direction, or revised prior releases block this path. Have corrections separately reviewed; do not bypass the checks or substitute scores for stats. The report lists snapshot and ledger checksums, matched IDs, and all 37 market deltas. Keep the audit files and raw provider data private; share only approved summaries and release artifacts.

This draft supplies the shadow checks only. Before unattended PR creation, prove parity with a frozen approved snapshot, run a complete later matchday, and verify access to a feed authorized for automated use. No release can be merged or deployed without separate approval.

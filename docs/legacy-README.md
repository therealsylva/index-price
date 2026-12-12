> Archived RC3 material. For current updates use the [RC4 guide](../README.md). Historical paths are relative to the repository root.

# Index Price

Deterministic football-index calculation and public price-only publications.

This repository owns the repeatable path from a declared batch of completed
sporting data to the next canonical price publication. A routine update should
require new data plus a batch manifest—not a new date-specific program.

The current publication is **9 December 2026, 22:04 UTC**, stored as release
**2026-12-10** to keep the earlier December 9 checkpoint immutable. It covers
all nine December 9 Champions League matches and the completed Rayo Vallecano
vs Athletic Club LaLiga fixture. The release adds 312 movements for 25,237
cumulative movements and 12,419 price rows.

The calculator covers the five top domestic leagues and all stages of the
Champions League, Europa League and Conference League, including qualification.
International matches, domestic cups and friendlies remain outside its scope.
The dated update includes source-discovery and preflight audits reconciling
results, match identities, kickoff times, scores, goal timelines and player
statistics. Raw provider payloads remain outside this repository.

Earlier accepted checkpoints retain their original history; they have not been
replayed to backfill UEFA main-stage games excluded before 1 November.

## Update prices

Requires Python 3.11+ and Node.js 22+. Copy and edit the example batch manifest,
listing the exact FotMob match IDs expected in the window:

```sh
cp examples/update-batch.example.json /tmp/update-batch.json
```

Then run the same command for every batch:

```sh
python3 tools/update_rc3.py \
  --matches /path/to/new-match-json \
  --archive-root /path/to/restored-calibration-archive \
  --batch /tmp/update-batch.json \
  --dry-run
```

For a small batch, add `--use-prior-baselines` to use the verified comparison
population in `manual-baselines.json`. Add `--allow-intraday` if the prior
checkpoint or new cutoff is outside 00:00 UTC. If the cutoff date already has
an immutable release, an intraday batch can use the next date as an explicit
release label with `--publication-date YYYY-MM-DD`. The manifest and runtime
retain the actual cutoff.

Remove `--dry-run` only after reviewing the candidate summary. The command:

1. validates the exact UTC window and expected match IDs;
2. advances the saved RC3.1 state using only completed in-scope matches;
3. projects the candidate into price-only shards;
4. verifies hashes, schemas, bands, movements, and counts in a staging area;
5. writes the immutable dated publication, audit receipt, next calculator state,
   and finally advances `football/current.json`.

It refuses an incomplete or unexpected batch, a broken price chain, a reference
change without a movement, a future event, or an attempt to overwrite a dated
publication. Additive entity debuts must start from the canonical 1,000
reference; existing entities cannot disappear from a later publication. Raw
provider payloads stay outside this repository.

The batch format is standardized by
[`schemas/update-batch.v1.schema.json`](schemas/update-batch.v1.schema.json).
The current operator example is
[`examples/update-batch.example.json`](examples/update-batch.example.json).

## What is public and reproducible

- `tools/compute.py` is the versioned FotMob adapter and accepted incremental
  RC3.1 Extended forward-bridge calculator.
- `tools/publish.py` deterministically creates the public feed and row hashes.
- `tools/update_rc3.py` is the single transactional operator command.
- `config/native-policy-v2.json` is the audit-bound RC3.1 policy package.
- `config/publication-v3.json` contains the exact public band parameters.
- `state/current.json` selects an immutable, hash-committed detailed checkpoint
  and cumulative movement ledger needed to calculate the next batch.
- `updates/YYYY-MM-DD/` records each future batch manifest, receipt, audit, and
  human-readable summary without storing licensed source payloads.

The current provider bridge remains explicit about its limitations in each
receipt: available progression proxies, current-window fallback baselines,
saved-price initialization for the unpublished result-rating state, and held
unresolved player identities. An unresolved identity is never guessed.

This workflow standardizes and exposes the accepted bridge; it does not enable
production automatic reference movement or waive the policy package's separate
activation and shadow-market gates.

## Consume prices

Runtime clients should start with `football/current.json`, verify its
`manifestSha256`, and then verify each shard selected by that manifest. All
prices are integer micro-units; divide by `1,000,000` for display.

The production frontend should still consume the backend API/WebSocket, not poll
GitHub. The backend is the serving and market-runtime layer; this repository is
the transparent calculation, checkpoint, audit, and canonical publication
layer. Keeping those roles separate avoids turning a source repository into a
runtime API while still making price formation inspectable and replayable.

`automaticReferenceMovement: false` means trading activity cannot move the
official sporting reference automatically. A verified sporting batch run by
this calculator can produce the next reviewed reference publication.

## Market price histories

The [fixture-conditioned market history](market-history/README.md) adds full
August 1–October 23 price files for the approved 15 clubs, 15 athletes and eight
pairs. Sporting references and bands remain the canonical inputs; generation,
context receipts, reconstruction conventions and checks are documented there.

## Verify and test

```sh
npm test
```

The regression suite checks that the checked-in detailed state reproduces every
current public reference and movement, and that the band code reproduces every
changed entity declared by the active manifest. It also creates the same
synthetic publication twice, checks byte determinism, and verifies the staged
feed with the public verifier.

To verify only the current public publication:

```sh
node tools/verify.mjs
```

The verifier rejects altered hashes, duplicate entities or movements, invalid
`L < R < U` bands, count mismatches, unsafe paths, and unexpected public fields.

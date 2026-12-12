# BlackBook football index

**RC4 supersedes RC3 for all routine index updates from 12 December 2026.** The [methodology](docs/RC4-methodology.md) defines the calculation. The [current release](rc4/current.json) identifies the last completed match date and checksums. The [first RC4 market table](rc4/releases/2026-12-11/markets.csv) covers 37 markets.

## Update the index

Use Python 3.12. Supply a refreshed full [Opta snapshot](rc4/README.md) starting in 2014/15. Keep the raw files and replay audit outside the repository. Set DAY to the final reconciled match date and OUT to a new directory.

```sh
python3 -m pip install -r rc4/requirements.txt
npm run verify
npm run update -- "$SOURCE" "$OUT" --through "$DAY" --publish
npm run verify
```

Omit `--publish` to preview in a fresh audit directory. The equivalent direct command is `python3 tools/update.py "$SOURCE" "$OUT" --through "$DAY" --publish`. Publication stages files in the checkout for review. It never pushes or deploys. Each new release must advance the match date and game count and retain prior entities. Reconcile missing fixtures and history corrections before accepting a release. See the [operator checklist](instructionmodel.md).

Read the date from `rc4/current.json` and open `rc4/releases/<asOf>/`. The compressed CSV contains every reference and band. The market table ranks clubs, players and pairs separately. The summary records coverage. Check the three file hashes with `npm run verify`.

## Compatibility

The older football and state pointers remain for existing RC3 consumers and historical comparisons. The VPS and open positions require separate migration. Do not feed RC4 prices to the RC3 deployment scripts. Archived [publication notes](docs/legacy-README.md) and [operating instructions](docs/legacy-instructionmodel.md) apply only to RC3. Use `npm run verify:rc3` to check that archive.

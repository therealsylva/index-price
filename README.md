# BlackBook football index

**RC4 supersedes RC3 for all routine index updates from 12 December 2026.** The [methodology](docs/RC4-methodology.md) defines the calculation. The [current release](rc4/current.json) identifies the last completed match date and checksums. The [first RC4 market table](rc4/releases/2026-12-11/markets.csv) covers 37 markets.

## Update the index

Use Python 3.12. Routine updates consume a private checkpoint and only newly completed, reconciled match statistics. The existing prices alone cannot reconstruct the forecast. Bootstrap the checkpoint once from the exact historical Opta snapshot used for the published baseline.

```sh
python3 -m pip install -r rc4/requirements.txt
npm run verify
npm run update -- "$HISTORICAL_SOURCE" "$BOOTSTRAP_OUT" --through 2026-12-11 --bootstrap
npm run update -- "$BATCH_JSON" "$OUT" --through "$DAY" --checkpoint "$BOOTSTRAP_OUT/checkpoint.npz" --publish
npm run verify
```

Bootstrap must reproduce every published reference, band, last appearance and summary count; it does not publish. For later updates use the checkpoint from the last accepted release, not the initial bootstrap. Keep checkpoints and normalized provider inputs in durable private storage outside the repository. The release pointer binds the new checkpoint by SHA-256. Do not discard an accepted checkpoint until its successor is backed up. A changed engine or historical correction requires a reviewed rebootstrap.

The normalized batch uses canonical RC4 IDs, independently reconciled expected match IDs, dates, final scores, positions, minutes and explicit statistical fields. See [batch format](rc4/BATCH.md). Omit `--publish` for a preview. Publication stages files in the checkout for review, never pushes or deploys. Keep the existing UTC-date batching convention until intraday sequencing is separately approved.

Read the date from `rc4/current.json` and open `rc4/releases/<asOf>/`. The compressed CSV contains every reference and band. The market table ranks clubs, players and pairs separately. The summary records coverage. Check the three file hashes with `npm run verify`.

## Compatibility

The older football and state pointers remain for existing RC3 consumers and historical comparisons. The VPS and open positions require separate migration. Do not feed RC4 prices to the RC3 deployment scripts. Archived [publication notes](docs/legacy-README.md) and [operating instructions](docs/legacy-instructionmodel.md) apply only to RC3. Use `npm run verify:rc3` to check that archive.

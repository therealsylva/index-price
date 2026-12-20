# Native RC4 price updates

Run from the index-price checkout with rc4, tools and native-rc4 present.

- `bash native-rc4/rollout.sh --verify` checks the current release hashes and summary, prepares the wire files and checks the resulting manifest offline.
- On the production VPS, back up PostgreSQL and run `bash native-rc4/rollout.sh --apply`. The API and matching engine must be running. The command checks the plan, pauses an active maker, publishes the official release, verifies the database and runtime bands, restarts the API and checks for outstanding corrections before resuming the maker. If interrupted after pausing, resolve the reported failure and rerun the same release to finish verification and resume the maker.
- The old rollout_dec14.sh command delegates to rollout.sh. Neither command deploys Trading Desk code or changes the registry.

rc4/current.json selects the release. Its UTC day closes at midnight the next day, followed by the 72-hour band horizon. Keep all dated release folders from the 2026-12-11 metadata baseline onward. The adapter uses compact snapshots through the selected day to preserve previous references and versions. It does not replay matches. Versions count changes between published snapshots, so multiple matches in a single batch can produce one movement. Event timestamps use the end of the last played UTC day.

The native backend validates wire shards before publication. A newer saved release blocks rollback. Live market changes and newer market publications are guarded separately. The current production registry has 37 markets. Account and trading state are retained.

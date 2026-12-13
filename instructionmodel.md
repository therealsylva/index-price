# BlackBook index update instructions

“Update the index” means RC4. Use the [official rules](docs/RC4-methodology.md) and [commands](README.md). RC3 is historical. Never fall back to it when RC4 inputs are missing.

1. Verify rc4/current.json and read its asOf and games fields. Check out the latest default branch before calculating.
2. Reconcile newly completed games in all five leagues and all three UEFA competitions, including qualifying. Confirm dates, identities, scores, lineups and coverage against the normalized latest-match batch and an independent fixture schedule. Record any historical corrections. A match-count increase alone cannot establish completeness.
3. Restore the verified private checkpoint matching the published release and apply only the reconciled new dates. A one-time bootstrap from the exact historical snapshot is required if no checkpoint exists. Never approximate expectation state from prices. Inspect fixtures.csv, movements.csv and summary.json. Verify the expected fixture IDs, both club scores, profile gaps and price continuity. Report missing inputs explicitly.
4. Stage the dated RC4 release and current pointer with the documented command. Verify hashes, inspect changes to the 37 markets, and open a PR with the cutoff, coverage and material moves. Keep provider data private. Never overwrite an earlier release.
5. Report calculation, merge and live deployment separately. Updating the index does not authorize changing open positions, orders or live services.

# Manual RC4 batch format

Supply one JSON file with `from` equal to the current RC4 cutoff,
`through` equal to the final complete match date, `expected_match_ids`
from an independently reconciled schedule, and `fixtures` containing
exactly those matches.

Each fixture contains `match_id` (stable canonical Opta ID or a stable
cross-provider ID mapped before ingestion), `date` (UTC YYYY-MM-DD),
`competition` (one of the eight source.py codes), `season` (e.g.
2026-2027), `status` ("Played"), optional `neutral` boolean,
`home` and `away` objects with canonical `id`, `name`, integer
`goals`, and a `players` array.

Each player has canonical `id`, `name`, `side` (0 home, 1 away),
`minutes`, optional `position`, `flank`, `sub_position` and
`stats`. Include confirmed unused substitutes with zero minutes and
null stats. Active players must be represented, including those without
event coverage. A non-null stats object must contain every field in
source.FIELDS with a numeric value or explicit null; goals must be
known. A measured zero is not the same as unavailable. A missing
denominator or counter contributes neutral statistical surprise under
the existing model. Never invent a number. Club metrics are aggregated
from player profiles using the existing RC4 rules.

FotMob IDs must be cross-referenced to canonical RC4 entities; do not
create duplicate players or clubs by switching providers. A raw FotMob
payload is not this schema. Run `python rc4/fotmob.py < request.json > fixture.json`. The request contains
a canonical fixture without players and a mapping object with numeric FotMob
match, home and away IDs plus players keyed by FotMob ID with canonical ID
values. Optional new_unused lists verified first-time unused substitutes
without a canonical record. Crosswalks require human review. Unavailable
metrics stay null. Resolve own goals manually if scorer totals differ.

Pass a separate --calendar JSON with from, through and matches, containing
the independent schedule mapped to the same match_id, date, competition,
home and away IDs and goals. The updater checks agreement. The operator
must verify that the schedule was obtained independently.

The generated checkpoint contains forecast accumulators, not just
prices. Keep it in durable private storage, and retain the original
historical source snapshot for recovery. Do not commit checkpoint.npz,
raw match JSON, Parquet inputs or the replay audit to this public repo.

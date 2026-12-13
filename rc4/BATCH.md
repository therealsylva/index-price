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
payload is not this schema. The automatic provider-to-canonical adapter
and fixture completeness verification are separate tasks; manual
normalized batches are supported now.

The generated checkpoint contains forecast accumulators, not just
prices. Keep it in durable private storage, and retain the original
historical source snapshot for recovery. Do not commit checkpoint.npz,
raw match JSON, Parquet inputs or the replay audit to this public repo.

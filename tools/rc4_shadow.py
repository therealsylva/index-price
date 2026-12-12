"""Replay RC4 against a verified baseline, then audit a matchday without publishing."""

import argparse
import csv
import gzip
import json
import subprocess
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import update

TABLES = ("fixtures", "lineups", "player_stats")
PRICE = ("entity_id", "reference", "lower", "upper", "last_played")
BANDS = PRICE[1:4]
MATCH = ("match_id", "date", "competition", "home", "away", "home_goals", "away_goals")


def read(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def rows(path, key, fields):
    result = {}
    for row in read(path):
        if not row[key] or row[key] in result:
            raise ValueError(f"Blank or duplicate {key} in {path.name}")
        result[row[key]] = tuple(row[k] for k in fields)
    return result


def snapshot(source):
    result = {}
    for table in TABLES:
        paths = [source / f"{prefix}{table}.parquet" for prefix in ("", "opta_")]
        found = [p for p in paths if p.is_file()]
        if len(found) != 1:
            raise ValueError(f"Exactly one parquet file is required for {table}")
        result[found[0].name] = update.digest(found[0])
    return result


def reproduce(out, release):
    for name in ("markets.csv", "summary.json"):
        if (out / name).read_bytes() != (release / name).read_bytes():
            raise ValueError(f"Approved baseline mismatch: {name}")
    if rows(out / "index.csv", "entity_id", PRICE) != rows(
        release / "prices.csv.gz", "entity_id", PRICE
    ):
        raise ValueError("Approved baseline mismatch: entity prices or bands")


def reconcile(before, after, expected, since, through):
    start = rows(before, "match_id", (*MATCH, "both_full"))
    finish = rows(after, "match_id", (*MATCH, "both_full"))
    plan = rows(expected, "match_id", MATCH)
    if not plan or any(not since < date.fromisoformat(r[1]) <= through for r in plan.values()):
        raise ValueError("Expected fixtures must cover the new date window")
    historical = {k: v for k, v in finish.items() if date.fromisoformat(v[1]) <= since}
    if historical != start:
        raise ValueError("Historical fixture change; review correction separately")
    new = finish.keys() - historical.keys()
    if new != plan.keys():
        missing, extra = sorted(plan.keys() - new), sorted(new - plan.keys())
        raise ValueError(f"Fixture reconciliation failed: missing={missing}, extra={extra}")
    for k in sorted(new):
        if finish[k][:-1] != plan[k]:
            raise ValueError(f"Fixture details disagree for {k}")
        if finish[k][-1] != "1":
            raise ValueError(f"Post-match profiles incomplete for {k}")
    if max(date.fromisoformat(plan[k][1]) for k in new) != through:
        raise ValueError("Requested through date has no completed fixtures")
    return sorted(new)


def deltas(previous, candidate):
    old = rows(previous, "symbol", ("kind", *BANDS))
    current = rows(candidate, "symbol", ("kind", *BANDS))
    if len(old) != 37 or old.keys() != current.keys():
        raise ValueError("RC4 tradable roster or pair orientation changed")
    result = []
    for symbol, (kind, before, old_lower, old_upper) in old.items():
        new_kind, reference, lower, upper = current[symbol]
        lo, ref, hi = map(Decimal, (lower, reference, upper))
        if new_kind != kind or not all(x.is_finite() for x in (lo, ref, hi)) or not 0 < lo < ref < hi:
            raise ValueError(f"Invalid RC4 market: {symbol}")
        result.append(dict(symbol=symbol, kind=kind, previous=before, reference=reference,
                           lower=lower, upper=upper, previous_lower=old_lower, previous_upper=old_upper,
                           change_pct=f"{(ref / Decimal(before) - 1) * 100:.6f}"))
    return result


def replay(source, out, through):
    subprocess.run(
        [sys.executable, str(update.ROOT / "tools/update.py"), str(source), str(out),
         "--through", through.isoformat()],
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Approved local three-file snapshot")
    parser.add_argument("out", type=Path, help="New private audit directory")
    parser.add_argument("--through", type=date.fromisoformat, required=True)
    parser.add_argument("--expected", type=Path, help="Independent final-fixture ledger CSV")
    args = parser.parse_args()
    source, out = args.source.resolve(), args.out.resolve()
    if any(p.is_relative_to(update.ROOT) for p in (source, out)) or (
        args.expected and args.expected.resolve().is_relative_to(update.ROOT)
    ):
        parser.error("Keep source, fixture ledger and outputs outside the checkout")
    old = update.verify()
    since = date.fromisoformat(old["asOf"])
    if args.through < since or (args.through > since) != bool(args.expected):
        parser.error("Provide an independent fixture ledger only for a later matchday")
    sources = snapshot(source)
    ledger_hash = update.digest(args.expected) if args.expected else None
    out.mkdir(parents=True, exist_ok=False)
    release = update.RC4 / "releases" / since.isoformat()
    replay(source, out / "baseline", since)
    reproduce(out / "baseline", release)
    report = dict(baseline=old, through=args.through.isoformat(), source_sha256=sources,
                  expected_sha256=ledger_hash)
    if args.expected:
        replay(source, out / "candidate", args.through)
        match_ids = reconcile(out / "baseline/fixtures.csv", out / "candidate/fixtures.csv",
                              args.expected, since, args.through)
        summary = json.loads((out / "candidate/summary.json").read_text())
        if summary["last"] != report["through"] or summary["games"] != old["games"] + len(match_ids):
            raise ValueError("Replay cutoff or match count disagrees with fixture ledger")
        report.update(match_ids=match_ids, markets=deltas(release / "markets.csv",
                                                         out / "candidate/markets.csv"))
    if snapshot(source) != sources or update.verify() != old or (
        args.expected and update.digest(args.expected) != ledger_hash
    ):
        raise ValueError("Source, fixture ledger or release changed during replay")
    (out / "review.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Shadow review saved to {out / 'review.json'}")


if __name__ == "__main__":
    main()

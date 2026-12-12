"""One command from raw parquet to an independent candidate index."""

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import date
from itertools import groupby
from pathlib import Path

import numpy as np
from model import CLUB, ROLES, Forecast, damp
from source import COMPETITIONS, FIELDS, load

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from publish import band, load_band_policy


def role(pos, flank, sub, prior):
    if pos in ("Substitute", ""):
        if prior != 8:
            return prior
        pos = sub
    wide = flank in ("Left", "Right")
    if pos == "Defender":
        return 5 if wide else 6
    if wide and pos in ("Striker", "Midfielder", "Attacking Midfielder", "Attacker"):
        return 1
    return {
        "Striker": 0,
        "Attacker": 0,
        "Attacking Midfielder": 2,
        "Midfielder": 3,
        "Defensive Midfielder": 4,
        "Wing Back": 5,
        "Goalkeeper": 7,
    }.get(pos, 8)


def read_rc3():
    pointer = json.loads((ROOT / "state/current.json").read_text())
    rows = {}
    for path in sorted((ROOT / "state" / pointer["publication"]).glob("index-*.json")):
        for x in json.loads(path.read_text())["rows"]:
            rows[x["entity_id"]] = x
    return pointer["asOf"][:10], rows


def limits(ref, delta, club, profile, policy):
    # Use the full-evidence v3 reserve without a density adjustment.
    lo, hi = band(ref, 1_000_000, profile, "CLUB" if club else "PLAYER", delta, policy)
    prev = round(ref * np.exp(-delta / 1e6))
    if club and abs(ref - prev) * 100 >= 2 * prev:
        if delta > 0:
            lo = max(lo, prev + 1)
        else:
            hi = min(hi, prev - 1)
    if not 0 < lo < ref < hi:
        raise ValueError("Invalid band")
    return lo, hi


def export_markets(out):
    """Build the candidate roster separately from historical instruments."""
    from decimal import Decimal
    from market_history import pair_band

    source = ROOT / "market-history/2026-11-06/inputs/instruments.json"
    roster = json.loads(source.read_text())
    with (out / "index.csv").open() as f:
        index = {r["entity_id"]: r for r in csv.DictReader(f)}
    legs = {}
    with (out / "markets.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["kind", "rank", "symbol", "name", "reference", "lower", "upper"]
        )
        for kind in ("clubs", "athletes", "pairs"):
            rows = []
            if kind == "pairs":
                for symbol in (
                    "BAR/RMD",
                    "MCI/MUN",
                    "ACM/INT",
                    "BAY/BVB",
                    "ARS/CHE",
                    "HLD/MBP",
                    "LMY/RAPH",
                    "MBP/VJR",
                ):
                    a, b = symbol.split("/")
                    rows.append((symbol, symbol, pair_band(legs[a], legs[b])))
            else:
                for symbol, name, key, _ in roster[kind]:
                    if symbol == "OSI":
                        continue
                    legs[symbol] = tuple(
                        int(Decimal(index[key][col]) * 1_000_000)
                        for col in ("reference", "lower", "upper")
                    )
                    rows.append((symbol, name, legs[symbol]))
            rows.sort(key=lambda row: -row[2][0])
            for rank, (symbol, name, values) in enumerate(rows, 1):
                writer.writerow(
                    [kind, rank, symbol, name, *(f"{v / 1e6:.6f}" for v in values)]
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--through", type=date.fromisoformat, default=date.today())
    args = parser.parse_args()
    out = args.out.resolve()
    if out.is_relative_to(ROOT):
        parser.error("Use an output folder outside the repository")
    out.mkdir(parents=True, exist_ok=False)
    policy = load_band_policy(ROOT / "config/publication-v3.json")
    cutoff, old = read_rc3()
    games, db = load(args.source, args.through)
    print("Loaded", len(games), "matches", flush=True)
    names = {"club:" + g[i]: g[i + 2] for g in games for i in (5, 6)}
    names.update(
        {
            "player:" + i: n
            for i, n in db.sql(
                "select player_id,last(player_name order by game) from appearances group by player_id"
            ).fetchall()
        }
    )
    keys = list(names)
    index = {k: i for i, k in enumerate(keys)}
    size = len(keys)
    model = Forecast(size, len(COMPETITIONS))
    last_role = np.full(size, 8)
    last_profile = np.full(size, "BASIC_PARTIAL", dtype="U14")
    value = np.full(size, 1_000_000_000, dtype=np.int64)

    change = np.zeros(size, dtype=np.int64)
    num = np.zeros(size, dtype=int)
    profiles = np.zeros(size, dtype=int)
    rolling = np.zeros((7, size), dtype=np.int64)
    last_day = -1
    comparison = None
    counts = Counter()
    seasonal = Counter()
    europe = Counter()
    field_index = {k: i for i, k in enumerate(FIELDS)}
    club_goals = field_index["goals"]
    conceded = field_index["goalsConceded"]
    export = open(out / "movements.csv", "w", newline="")
    ledger = csv.writer(export)
    ledger.writerow(
        [
            "date",
            "match_id",
            "entity_id",
            "role",
            "minutes",
            "profile",
            "previous_micros",
            "delta_log_ppm",
            "reference_micros",
            "expected_goals_per90",
            "expected_result_utility",
        ]
    )
    coverage = open(out / "fixtures.csv", "w", newline="")
    audit = csv.writer(coverage)
    audit.writerow(
        [
            "date",
            "match_id",
            "competition",
            "home",
            "away",
            "home_goals",
            "away_goals",
            "home_profiles",
            "away_profiles",
            "home_active",
            "away_active",
            "both_full",
            "expected_home",
            "expected_away",
            "home_result_score",
            "away_result_score",
            "home_stat_score",
            "away_stat_score",
            "home_combined",
            "away_combined",
        ]
    )
    # Read bounded chunks so memory does not grow with the replay length.
    for chunk, part in enumerate(groupby(games, key=lambda g: (g[2].year, g[2].month))):
        _, part = part
        block = list(part)
        rows = db.execute(
            "select * from appearances where game between ? and ? order by game,side_id,player_id",
            [block[0][0], block[-1][0]],
        ).fetchall()
        by_game = {i: list(r) for i, r in groupby(rows, key=lambda row: row[0])}
        for dt, events in groupby(block, key=lambda g: g[2]):
            batch = list(events)
            day = dt.toordinal()
            if dt.isoformat() > cutoff and comparison is None:
                comparison = value.copy(), num.copy()
            if last_day >= 0 and day <= last_day:
                raise ValueError("A calendar day was split between batches")
            for j in range(max(last_day + 1, day - 6), day + 1):
                rolling[j % 7] = 0
            last_day = day
            clubs = len(batch) * 2
            club_ids = [index["club:" + g[k]] for g in batch for k in (5, 6)]
            goals = np.array([g[k] for g in batch for k in (9, 10)])
            teams = np.repeat([COMPETITIONS.index(g[3]) for g in batch], 2)
            venue = np.array([v for g in batch for v in ([2, 2] if g[11] else [0, 1])])
            people = []
            positions = []
            duration = []
            side = []
            events_raw = []
            missed = []
            for j, g in enumerate(batch):
                for row in by_game.get(g[0], []):
                    _, s, p, _, pos, flank, sub, mins, observed, *stats = row
                    pid = index["player:" + p]
                    if mins is None or mins < 0:
                        continue
                    if mins == 0:
                        missed.append(pid)
                        continue
                    people.append(pid)
                    positions.append(role(pos, flank, sub, last_role[pid]))
                    duration.append(min(120, mins))
                    side.append(j * 2 + s)
                    events_raw.append(
                        [x or 0 for x in stats] if observed else [np.nan] * len(FIELDS)
                    )
            ids = np.array(club_ids + people)
            if len(np.unique(ids)) != len(ids):
                raise ValueError(f"Duplicate active entity on {dt}")
            roles = np.array([CLUB] * clubs + positions)
            sides = np.array(list(range(clubs)) + side)
            mins = np.array([90] * clubs + duration, dtype=float)
            people_raw = np.asarray(events_raw, dtype=float).reshape(-1, len(FIELDS))
            observed = np.isfinite(people_raw[:, 0])
            active = np.bincount(sides[clubs:], minlength=clubs)
            full = np.bincount(sides[clubs:][observed], minlength=clubs)
            club_raw = np.zeros((clubs, len(FIELDS)))
            np.add.at(club_raw, sides[clubs:], people_raw)
            complete = (full >= 11) & (full == active)
            club_raw[~complete] = np.nan
            club_raw[:, club_goals] = goals
            club_raw[:, conceded] = goals[np.arange(clubs) ^ 1]
            raw = np.vstack([club_raw, people_raw])
            status = np.r_[complete, observed]
            q, rates, expected, forecast, ready, result, performance = model.evaluate(
                day, ids, roles, teams[sides], venue[sides], sides, goals, mins, raw
            )
            model.miss(missed)
            if not np.isfinite(q).all():
                raise ValueError("Nonfinite forecast")
            combined = q[:clubs].copy()
            q = damp(q, value[ids], roles == CLUB)
            cap = np.where(roles == CLUB, 60000, 80000)
            week = np.where(roles == CLUB, 100000, 120000)
            accumulated = rolling[:, ids].sum(axis=0)
            delta = np.rint(np.clip(q * cap, -cap, cap)).astype(np.int64)
            delta = np.clip(delta, -week - accumulated, week - accumulated)
            delta = np.where((q * delta) < 0, 0, delta)
            delta[q == 0] = 0
            before = value[ids]
            after = np.rint(before * np.exp(delta / 1e6)).astype(np.int64)
            floor = (roles == CLUB) & (after < 500_000_000)
            after[floor] = 500_000_000
            delta[floor] = np.rint(1e6 * np.log(after[floor] / before[floor])).astype(
                np.int64
            )
            if np.any(after <= 0) or np.any(abs(delta) > cap):
                raise ValueError("Movement outside limits")
            rolling[day % 7, ids] = delta

            value[ids] = after
            change[ids] = delta
            last_role[ids] = roles
            last_profile[ids] = np.where(status, "EXTENDED", "BASIC_PARTIAL")
            num[ids] += 1
            profiles[ids] += status.astype(int)
            counts["bench_zero_minutes"] += len(missed)
            counts["active_player_rows"] += len(people)
            counts["observed_player_rows"] += int(observed.sum())
            counts["unknown_role_rows"] += int((roles == 8).sum())
            counts["cap_hits"] += int((np.abs(delta) == cap).sum())
            for j, g in enumerate(batch):
                k = 2 * j
                ok = bool(complete[k] and complete[k + 1])
                seasonal[g[4], ok] += 1
                if g[3] in COMPETITIONS[5:] and "2026-09" <= str(dt) < "2026-11":
                    europe[g[3], ok] += 1
                audit.writerow(
                    [
                        dt,
                        g[1],
                        g[3],
                        g[7],
                        g[8],
                        *goals[k : k + 2],
                        *full[k : k + 2],
                        *active[k : k + 2],
                        int(ok),
                        *rates[k : k + 2],
                        *result[k : k + 2],
                        *performance[k : k + 2],
                        *combined[k : k + 2],
                    ]
                )
            for j, i in enumerate(ids):
                s = sides[j]
                eg = rates[j] if j < clubs else (forecast[j, 0] if ready[j, 0] else "")
                ledger.writerow(
                    [
                        dt,
                        batch[s // 2][1],
                        keys[i],
                        ROLES[roles[j]],
                        mins[j],
                        last_profile[i],
                        before[j],
                        delta[j],
                        after[j],
                        eg,
                        expected[s],
                    ]
                )
        if chunk % 10 == 0:
            print(dt, block[-1][0] + 1, flush=True)
    export.close()
    coverage.close()
    if comparison is None and str(games[-1][2]) == cutoff:
        comparison = value.copy(), num.copy()
    with open(out / "index.csv", "w", newline="") as file:
        w = csv.writer(file)
        w.writerow(
            [
                "entity_id",
                "name",
                "role",
                "reference",
                "lower",
                "upper",
                "matches",
                "observed_profiles",
                "minutes",
                "last_played",
                "rc3_reference",
                "rc4_on_rc3_date",
            ]
        )
        for i in np.lexsort((np.asarray(keys), -value)):
            if not num[i]:
                continue
            key = keys[i]
            baseline = old.get(key, {})
            lo, hi = limits(
                int(value[i]),
                int(change[i]),
                last_role[i] == CLUB,
                last_profile[i],
                policy,
            )
            w.writerow(
                [
                    key,
                    baseline.get("display_name", names[key]),
                    ROLES[last_role[i]],
                    value[i] / 1e6,
                    lo / 1e6,
                    hi / 1e6,
                    num[i],
                    profiles[i],
                    model.minutes[i],
                    date.fromordinal(int(model.last[i])),
                    baseline.get("reference", ""),
                    comparison[0][i] / 1e6 if comparison and comparison[1][i] else "",
                ]
            )
    export_markets(out)
    report = dict(
        first=str(games[0][2]),
        last=str(games[-1][2]),
        games=len(games),
        rc3_day=cutoff,
        clubs=int((last_role == CLUB).sum()),
        players=int(((num > 0) & (last_role != CLUB)).sum()),
        counts=dict(counts),
        seasons={
            s: [seasonal[s, True], seasonal[s, False]]
            for s in sorted(set(g[4] for g in games))
        },
        europe_sep_oct={
            c: [europe[c, True], europe[c, False]] for c in COMPETITIONS[5:]
        },
    )
    (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    main()

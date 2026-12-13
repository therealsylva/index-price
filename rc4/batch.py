"""Normalized, manually reconciled post-match inputs using canonical RC4 IDs.

Null means unavailable; a measured zero must be explicit. Provider identity
mapping is performed before ingestion, not guessed from player display names.
"""
from datetime import date
import json
import math

import duckdb
from source import COMPETITIONS, FIELDS


def load_batch(path, through, previous):
    doc = json.loads(path.read_text())
    if doc["from"] != previous or doc["through"] != through.isoformat():
        raise ValueError("Batch window must start at the checkpoint and end at --through")
    fixtures = doc["fixtures"]
    ids = [str(f["match_id"]) for f in fixtures]
    expected = [str(x) for x in doc["expected_match_ids"]]
    if not ids or len(set(ids)) != len(ids) or sorted(ids) != sorted(expected):
        raise ValueError("Incomplete or duplicate reconciled fixture set")
    games, rows = [], []
    for i, f in enumerate(sorted(fixtures, key=lambda x: (x["date"], str(x["match_id"])))):
        dt = date.fromisoformat(f["date"])
        if not date.fromisoformat(previous) < dt <= through:
            raise ValueError("Fixture outside batch window")
        if f["competition"] not in COMPETITIONS or f["status"] != "Played":
            raise ValueError("Only eligible completed fixtures")
        home, away = f["home"], f["away"]
        teams = [str(home["id"]), str(away["id"])]
        if not all(teams) or teams[0] == teams[1]:
            raise ValueError("Invalid canonical club identities")
        goals = [home["goals"], away["goals"]]
        if any(type(g) is not int or g < 0 for g in goals):
            raise ValueError("Invalid final score")
        games.append((i, str(f["match_id"]), dt, f["competition"], f["season"],
                      *teams, home["name"], away["name"], *goals, bool(f.get("neutral", False))))
        seen = set()
        active = [0, 0]
        for p in f["players"]:
            pid = str(p["id"])
            side = p["side"]
            mins = p["minutes"]
            if not pid or pid in seen or type(side) is not int or side not in (0, 1):
                raise ValueError("Invalid or duplicate player identity")
            seen.add(pid)
            if type(mins) not in (int, float) or not math.isfinite(mins) or not 0 <= mins <= 120:
                raise ValueError("Invalid player minutes")
            stats = p.get("stats")
            if stats is not None:
                if set(stats) != set(FIELDS) or stats["goals"] is None:
                    raise ValueError("All RC4 fields must be explicit, including unavailable nulls; goals required")
                if any(v is not None and (type(v) not in (int, float) or not math.isfinite(v) or v < 0) for v in stats.values()):
                    raise ValueError("Invalid player counter")
            if mins > 0:
                active[side] += 1
            if mins == 0 and stats is not None:
                raise ValueError("Zero-minute player cannot have an observed profile")
            rows.append((i, side, pid, p["name"], p.get("position", ""), p.get("flank", ""),
                         p.get("sub_position", ""), float(mins), stats is not None,
                         *([stats[k] for k in FIELDS] if stats is not None else [None] * len(FIELDS))))
        if min(active) < 11:
            raise ValueError("Missing active player identities")
    if games[-1][2] != through:
        raise ValueError("No completed match on requested cutoff")
    db = duckdb.connect(config={"threads": 2})
    db.execute("create table appearances(game bigint, side_id int, player_id varchar, player_name varchar, pos varchar, flank varchar, sub varchar, mins double, is_observed boolean, " +
               ",".join(k + " double" for k in FIELDS) + ")")
    db.executemany("insert into appearances values (" + ",".join("?" for _ in rows[0]) + ")", rows)
    return games, db

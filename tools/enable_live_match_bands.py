#!/usr/bin/env python3
"""Preview or schedule the December 8 live fixtures through the native admin API."""
import argparse
from datetime import datetime, timedelta, timezone
from getpass import getpass
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from time import monotonic, sleep
from urllib.request import Request, urlopen
from uuid import uuid4

from publish import load_previous_publication
from state_io import load_checkpoint


KICKOFF = datetime(2026, 12, 8, 20, tzinfo=timezone.utc)
MATCH_IDS = ("6106241", "6106262", "6106275", "6106282", "6106292", "6106319", "6106403")
CLUB_SYMBOLS = {9823: "BAY", 8634: "BAR", 8456: "MCI", 9847: "PSG", 10260: "MUN"}
PLAYER_SYMBOLS = {
    1029063: "OLI", 1156141: "MUS", 194165: "KANE", 675088: "ROD",
    696679: "RAPH", 1467236: "LMY", 737066: "HLD", 692984: "DEM",
    422685: "BRUNO",
}
API = "http://127.0.0.1:3000"
ROOT = Path(__file__).resolve().parents[1]
BACKEND_INDEX = Path("/opt/blackbook/index-backend/packages/index-price")


def api(path, token=None, payload=None):
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if payload is not None:
        headers.update({"Content-Type": "application/json", "X-Idempotency-Key": str(uuid4())})
    data = json.dumps(payload).encode() if payload is not None else None
    with urlopen(Request(API + path, headers=headers, data=data), timeout=15) as response:
        return json.load(response)


def live_match(match_id):
    url = f"https://www.fotmob.com/en/match/{match_id}?tab=lineup"
    request = Request(url, headers={"Cache-Control": "no-cache"})
    with urlopen(request, timeout=12) as response:
        page = response.read().decode()
    data = re.search(r'<script\b[^>]*\bid="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
    if not data:
        raise RuntimeError(f"Missing FotMob match details for {match_id}")
    match = json.loads(data.group(1))["props"]["pageProps"]
    general = match["general"]
    status = match["header"]["status"]
    kickoff = datetime.fromisoformat(general["matchTimeUTCDate"])
    if str(general["matchId"]) != match_id or general["parentLeagueId"] != 42 or kickoff != KICKOFF:
        raise RuntimeError(f"Unexpected FotMob fixture {match_id}")
    if not (status.get("started") and status.get("ongoing")) or status["finished"] or status["cancelled"]:
        return None
    if not KICKOFF <= datetime.now(timezone.utc) < KICKOFF + timedelta(minutes=125):
        return None
    return match


def on_pitch(match):
    content = match["content"]
    lineup = content["lineup"]
    teams = [lineup[k] for k in ("homeTeam", "awayTeam")]
    if not all(len(team["starters"]) == 11 for team in teams):
        raise RuntimeError("FotMob has no confirmed starting lineup")
    players = {int(player["id"]) for team in teams for player in team["starters"]}
    events = content["matchFacts"]["events"]["events"] or []
    for event in sorted(reversed(events), key=lambda event: (event.get("time") or 0, event.get("overloadTime") or 0)):
        if event["type"] == "Substitution":
            incoming, outgoing = event["swap"]
            players.discard(int(outgoing["id"]))
            players.add(int(incoming["id"]))
        if event.get("card") in {"Red", "RedCard", "SecondYellow", "YellowRed"} or event.get("isRedCard"):
            player_id = (event.get("player") or {}).get("id")
            if player_id is not None:
                players.discard(int(player_id))
    return players


def plan(items):
    catalog = {m["symbol"]: m for m in items if m["tradable"] and m["kind"] != "PAIR"}
    result = []
    for match_id in MATCH_IDS:
        match = live_match(match_id)
        if match is None:
            continue
        general = match["general"]
        teams = [general["homeTeam"], general["awayTeam"]]
        symbols = {CLUB_SYMBOLS.get(team["id"]) for team in teams}
        symbols.update(PLAYER_SYMBOLS.get(player) for player in on_pitch(match))
        targets = sorted(symbol for symbol in symbols if symbol in catalog)
        if not targets:
            continue
        ids = {catalog[symbol]["entityId"] for symbol in targets}
        pairs = sorted(m["symbol"] for m in items if m["tradable"] and m["kind"] == "PAIR"
                       and ids.intersection({m.get("numeratorEntityId"), m.get("denominatorEntityId")}))
        result.append((match_id, " vs ".join(team["name"] for team in teams), targets, sorted(ids), pairs))
    return result


def sync_match_checkpoint(release):
    bootstrap = json.loads((BACKEND_INDEX / "bootstrap-manifest.json").read_text())
    for filename, key in (("live-basis.json", "basisSha256"), ("manual-baselines.json", "manualBaselinesSha256")):
        if sha256((BACKEND_INDEX / filename).read_bytes()).hexdigest() != bootstrap[key]:
            raise RuntimeError(f"Native match calculator checksum mismatch for {filename}")
    forward, movements = load_checkpoint(ROOT / "state/current.json")
    _, manifest, snapshots, _ = load_previous_publication(ROOT / "football/current.json")
    if forward["as_of"] != release["asOf"] or manifest["asOf"] != release["asOf"]:
        raise RuntimeError("Official release and calculator checkpoint differ")
    checkpoint = json.dumps({"forward": forward, "movements": movements, "snapshots": snapshots},
                            separators=(",", ":"))
    # COPY text requires literal backslashes to be escaped before PostgreSQL parses the JSON.
    copied = checkpoint.replace("\\", "\\\\")
    sql = r"""
BEGIN;
SELECT pg_advisory_xact_lock(hashtextextended('admin-match-preparation', 0));
CREATE TEMP TABLE new_index_checkpoint (value jsonb, manifest_hash text) ON COMMIT DROP;
COPY new_index_checkpoint FROM STDIN;
""" + copied + "\t" + release["manifestSha256"] + "\n\\.\n" + r"""
DO $checkpoint$
DECLARE
    candidate jsonb := (SELECT value FROM new_index_checkpoint);
    expected_hash text := (SELECT manifest_hash FROM new_index_checkpoint);
    official jsonb := public.read_index_price_release();
    saved jsonb;
BEGIN
    SELECT checkpoint INTO STRICT saved FROM private.index_calculator_state WHERE id FOR UPDATE;
    IF official->>'manifestHash' IS DISTINCT FROM expected_hash
        OR (official->>'manifestText')::jsonb->>'asOf' IS DISTINCT FROM candidate->'forward'->>'as_of' THEN
        RAISE EXCEPTION 'Official index release must be active before syncing the match checkpoint';
    END IF;
    IF saved = candidate THEN RETURN; END IF;
    IF EXISTS (SELECT 1 FROM private.admin_matches
               WHERE state IN ('live', 'kickoff_preparing', 'fulltime_preparing')
                  OR (state = 'scheduled' AND kickoff_at <= clock_timestamp())) THEN
        RAISE EXCEPTION 'Finish the existing admin match publication before syncing its checkpoint';
    END IF;
    IF saved IS NOT NULL AND (
        (saved->'forward'->>'as_of')::timestamptz >= (candidate->'forward'->>'as_of')::timestamptz
        OR EXISTS (
            SELECT 1 FROM jsonb_array_elements(saved->'movements') AS old(event)
            LEFT JOIN jsonb_array_elements(candidate->'movements') AS new(event)
              ON old.event->>'entity_id' = new.event->>'entity_id'
             AND old.event->>'match_id' = new.event->>'match_id'
            WHERE old.event IS DISTINCT FROM new.event
        )
    ) THEN
        RAISE EXCEPTION 'The persisted match checkpoint diverges from this release';
    END IF;
    UPDATE private.index_calculator_state
       SET checkpoint = candidate, revision = revision + 1, updated_at = clock_timestamp()
     WHERE id;
END;
$checkpoint$;
COMMIT;
"""
    subprocess.run(["runuser", "-u", "postgres", "--", "psql", "-X", "-q",
                    "--dbname=blackbook_production", "--set=ON_ERROR_STOP=1"],
                   input=sql, text=True, check=True)


def verify_live_targets(targets):
    deadline = monotonic() + 70
    while monotonic() < deadline:
        current = {item["symbol"]: item for item in api("/v1/markets")["items"]}
        pending = {}
        for symbol, match_id in targets.items():
            market = current[symbol]
            reference = int(market["referenceTicks"])
            if (market.get("phase") != "kickoff" or str(market.get("matchId")) != match_id
                    or int(market["lowerTicks"]) != reference * 88 // 100
                    or int(market["upperTicks"]) != (reference * 112 + 99) // 100):
                pending[symbol] = match_id
        if not pending:
            print("Verified live bands for " + ", ".join(sorted(targets)))
            return
        sleep(2)
    raise RuntimeError("Live-band publication pending for " + ", ".join(sorted(pending)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Schedule the confirmed active matches")
    args = parser.parse_args()
    if not KICKOFF <= datetime.now(timezone.utc) < KICKOFF + timedelta(minutes=125):
        print("The December 8 live window has ended. No bands changed.")
        return
    items = api("/v1/markets")["items"]
    matches = plan(items)
    if not matches:
        print("No live fixtures with tradable markets. No bands changed.")
        return
    for match_id, label, symbols, _, pairs in matches:
        print(f"{match_id} {label} | {', '.join(symbols + pairs)}", flush=True)
    if not args.apply:
        return
    token = getpass("BlackBook admin access token: ")
    saved = {str(match["match_id"]): match for match in api("/v1/admin/matches", token)["items"]}
    release = json.loads((ROOT / "football/current.json").read_text())
    served = api("/v1/indices/catalog?limit=500")
    if served["asOf"] != release["asOf"]:
        raise RuntimeError("Deploy the verified official-index release before enabling live bands")
    sync_match_checkpoint(release)
    targets = {}
    for match_id, label, symbols, ids, _ in plan(api("/v1/markets")["items"]):
        state = saved.get(match_id, {}).get("state")
        if state in {"live", "kickoff_preparing"}:
            print(f"{match_id} already {state}")
            targets.update(dict.fromkeys(symbols, match_id))
            continue
        if state in {"complete", "fulltime_preparing"}:
            continue
        result = api(f"/v1/admin/matches/{match_id}/schedule", token, {
            "label": label, "entityIds": ids, "kickoffAt": KICKOFF.isoformat(),
            "reason": "Enable verified live Champions League bands",
        })
        print(f"{match_id} scheduled: {result['state']}", flush=True)
        targets.update(dict.fromkeys(symbols, match_id))
    if targets:
        verify_live_targets(targets)
    else:
        print("No matches remained eligible for a live-band publication.")


if __name__ == "__main__":
    main()

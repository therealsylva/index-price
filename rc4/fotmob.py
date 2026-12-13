"""Read a final FotMob match using a reviewed fixture and player crosswalk."""
import json
import re
from urllib.request import urlopen

from source import FIELDS

LABELS = {
    "goals": "Goals", "goalAssist": "Assists", "totalAttAssist": "Chances created",
    "ontargetScoringAtt": "Shots on target", "bigChanceMissed": "Big chances missed",
    "totalOffside": "Offsides", "bigChanceCreated": "Big chances created",
    "wonContest": "Successful dribbles", "accuratePass": "Accurate passes",
    "wasFouled": "Was fouled", "totalTackle": "Tackles", "interception": "Interceptions",
    "totalClearance": "Clearances", "outfielderBlock": "Blocks", "aerialWon": "Aerial duels won",
    "duelWon": "Duels won", "duelLost": "Duels lost", "errorLeadToGoal": "Error led to goal",
    "errorLeadToShot": "Errors led to shot", "saves": "Saves", "goalsConceded": "Goals conceded",
    "goodHighClaim": "High claim", "accurateCross": "Accurate crosses", "penaltyWon": "Penalties won",
    "fouls": "Fouls committed", "penaltyConceded": "Conceded penalty",
    "accurateLongBalls": "Accurate long balls",
}


def fetch(match_id):
    with urlopen(f"https://www.fotmob.com/match/{int(match_id)}", timeout=40) as response:
        html = response.read().decode()
    data = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not data:
        raise ValueError("Missing FotMob match report")
    return json.loads(data[1])["props"]["pageProps"]


def profile(player):
    values = {k: v["stat"] for group in player["stats"] for k, v in group["stats"].items()}
    if not values:
        return 0, None
    minutes = values["Minutes played"]["value"]
    stats = {field: values.get(LABELS.get(field), {}).get("value") for field in FIELDS}
    if player["isGoalkeeper"] and stats["goals"] is None:
        if "Goals" not in values:
            stats["goals"] = 0  # caller checks scoring totals against the final score
    stats["totalPass"] = values.get("Accurate passes", {}).get("total")
    stats["totalLongBalls"] = values.get("Accurate long balls", {}).get("total")
    if stats["aerialWon"] is not None and "total" in values["Aerial duels won"]:
        stats["aerialLost"] = values["Aerial duels won"]["total"] - stats["aerialWon"]
    return minutes, stats


def convert(fixture, mapping, report=None):
    mid = mapping["match"]
    data = report if report is not None else fetch(mid)
    info, header = data["general"], data["header"]
    if (str(mid) != info["matchId"] or info["matchTimeUTCDate"][:10] != fixture["date"]
            or not header["status"].get("finished") or header["status"].get("cancelled")):
        raise ValueError("Wrong or unfinished match")
    players = []
    for side, key in enumerate(("home", "away")):
        team = header["teams"][side]
        lineup = data["content"]["lineup"][key + "Team"]
        if (team["id"] != mapping[key] or team["id"] != lineup["id"]
                or team["score"] != fixture[key]["goals"] or len(lineup["starters"]) != 11):
            raise ValueError("Fixture mismatch")
        goals = 0
        for item in lineup["starters"] + lineup["subs"]:
            pid = str(item["id"])
            player = data["content"]["playerStats"][pid]
            if player["teamId"] != team["id"]:
                raise ValueError("Player on wrong side")
            minutes, stats = profile(player)
            if item in lineup["starters"] and not minutes:
                raise ValueError("Missing starter minutes")
            if stats:
                goals += stats["goals"]
            if pid not in mapping["players"] and not minutes and pid in mapping.get("new_unused", []):
                continue
            ident = mapping["players"][pid]
            position, flank = "Substitute", ""
            if item in lineup["starters"]:
                pos = item["positionId"]
                position = {1: "Goalkeeper", 3: "Defender", 5: "Wing Back", 6: "Defensive Midfielder",
                            7: "Midfielder", 8: "Attacking Midfielder", 10: "Striker", 11: "Striker"}[pos // 10]
                flank = "Right" if pos in (32,51,62,72,82,83) else "Left" if pos in (38,59,68,78,87,88) else ""
            players.append(dict(id=ident, name=item["name"], side=side, minutes=minutes,
                                stats=stats, position=position, flank=flank))
        if goals != team["score"]:
            raise ValueError("Scorer totals differ, reconcile own goals manually")
    return dict(fixture, players=players, status="Played")


if __name__ == "__main__":
    import sys
    request = json.load(sys.stdin)
    print(json.dumps(convert(request["fixture"], request["mapping"]), allow_nan=False))

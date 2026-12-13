"""Compare continuous replay to two successive daily checkpoint restores."""
from datetime import date
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from source import FIELDS, load
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import update


def delta(games, db, day, prior, target):
    fixtures = []
    for g in games:
        if str(g[2]) != day:
            continue
        players = []
        rows = db.execute("select * from appearances where game=?", [g[0]]).fetchall()
        for _, side, pid, name, pos, flank, sub, mins, observed, *stats in rows:
            if mins is None or mins < 0:
                continue
            players.append(dict(id=pid, name=name, side=side, minutes=mins,
                                position=pos, flank=flank, sub_position=sub,
                                stats=dict(zip(FIELDS, (x or 0 for x in stats))) if observed else None))
        fixtures.append(dict(match_id=g[1], date=day, competition=g[3], season=g[4],
                             status="Played", neutral=g[11], players=players,
                             home=dict(id=g[5], name=g[7], goals=g[9]),
                             away=dict(id=g[6], name=g[8], goals=g[10])))
    target.write_text(json.dumps({"from": prior, "through": day, "fixtures": fixtures,
                                  "expected_match_ids": [f["match_id"] for f in fixtures]}))


def run(root, source):
    update.RC4 = root
    update.CURRENT = root / "current.json"
    days = ["2026-12-09", "2026-12-10", "2026-12-11"]
    games, db = load(source, date.fromisoformat(days[-1]))
    for prior, day in zip(days, days[1:]):
        delta(games, db, day, prior, root / (day + ".json"))
    db.close()
    cmd = [sys.executable, "rc4/run.py"]
    old = None
    for day in days:
        out = root / day
        args = [source] if old is None else [
            root / (day + ".json"), "--resume", root / old["asOf"] / "checkpoint.npz",
            "--baseline", root / "releases" / old["asOf"]]
        subprocess.run(cmd + args + [out, "--through", day], check=True)
        update.publish(out, old)
        old = update.verify()
    continuous = root / "continuous"
    subprocess.run(cmd + [source, continuous, "--through", days[-1]], check=True)
    for name in ("index.csv", "markets.csv", "summary.json"):
        if (continuous / name).read_bytes() != (out / name).read_bytes():
            raise ValueError(f"Split replay differs in {name}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(tmp), Path(sys.argv[1]))

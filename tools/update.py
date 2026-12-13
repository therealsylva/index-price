"""Update the official RC4 football index. Production rollout is separate."""

import argparse
import csv
import gzip
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RC4 = ROOT / "rc4"
CURRENT = RC4 / "current.json"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def reconcile(batch_path, calendar_path):
    """Compare a separate final schedule to the batch, including both scores."""
    if batch_path.samefile(calendar_path):
        raise ValueError("Supply a separate reviewed schedule")
    batch = json.loads(batch_path.read_text())
    schedule = json.loads(calendar_path.read_text())
    if any(batch[k] != schedule[k] for k in ("from", "through")):
        raise ValueError("Different schedule window")

    def signature(f):
        return (f["match_id"], f["date"], f["competition"], f["home"]["id"],
                f["away"]["id"], f["home"]["goals"], f["away"]["goals"])

    expected = sorted(signature(f) for f in schedule["matches"])
    if not expected or expected != sorted(signature(f) for f in batch["fixtures"]):
        raise ValueError("Schedule differs from completed fixtures or final scores")


def verify():
    info = json.loads(CURRENT.read_text())
    folder = RC4 / "releases" / date.fromisoformat(info["asOf"]).isoformat()
    if info["methodology"] != "RC4" or set(info["sha256"]) != {
        "prices.csv.gz",
        "markets.csv",
        "summary.json",
    }:
        raise ValueError("Invalid RC4 release")
    for name, expected in info["sha256"].items():
        if digest(folder / name) != expected:
            raise ValueError(f"RC4 checksum failed for {name}")
    return info


def publish(out, old):
    summary = json.loads((out / "summary.json").read_text())
    day = date.fromisoformat(summary["last"]).isoformat()
    if old and (day <= old["asOf"] or summary["games"] <= old["games"]):
        raise ValueError("RC4 update must advance the last match date and match count")
    releases = RC4 / "releases"
    releases.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=releases) as tmp:
        stage = Path(tmp) / "release"
        stage.mkdir()
        for name in ("summary.json", "markets.csv"):
            shutil.copyfile(out / name, stage / name)
        seen = set()
        with (out / "index.csv").open() as f, (stage / "prices.csv.gz").open(
            "wb"
        ) as raw:
            with gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as z:
                fields = ("entity_id", "reference", "lower", "upper", "last_played")
                z.write((",".join(fields) + "\n").encode())
                for row in csv.DictReader(f):
                    key = row["entity_id"]
                    if key in seen or not 0 < float(row["lower"]) < float(
                        row["reference"]
                    ) < float(row["upper"]):
                        raise ValueError(f"Invalid RC4 price for {key}")
                    seen.add(key)
                    z.write((",".join(row[k] for k in fields) + "\n").encode())
        if len(seen) != summary["clubs"] + summary["players"]:
            raise ValueError("Incomplete price file")
        if old:
            with gzip.open(releases / old["asOf"] / "prices.csv.gz", "rt") as f:
                if any(r["entity_id"] not in seen for r in csv.DictReader(f)):
                    raise ValueError("Previous entity missing from replay")
        info = dict(
            methodology="RC4",
            asOf=day,
            games=summary["games"],
            sha256={p.name: digest(p) for p in sorted(stage.iterdir())},
        )
        info["checkpointSha256"] = digest(out / "checkpoint.npz")
        pointer = Path(tmp) / "next.json"
        pointer.write_text(json.dumps(info, indent=2) + "\n")
        if (verify() if CURRENT.exists() else None) != old:
            raise ValueError("RC4 release changed during replay")
        stage.rename(releases / day)
        pointer.replace(CURRENT)
    print(verify())


def main():
    if sys.argv[1:] == ["--verify"]:
        print(verify())
        return
    parser = argparse.ArgumentParser(
        description=__doc__, epilog="Use --verify alone to check the current release."
    )
    parser.add_argument("source", type=Path, help="Reconciled normalized match JSON (or historical Opta directory for --bootstrap)")
    parser.add_argument("--calendar", type=Path, help="Independently reconciled final schedule")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--checkpoint", type=Path, help="Private checkpoint from the current release")
    mode.add_argument("--bootstrap", action="store_true", help="Reconstruct the current published baseline once")
    parser.add_argument(
        "out", type=Path, help="New audit folder outside the repository"
    )
    parser.add_argument("--through", type=date.fromisoformat, required=True)
    parser.add_argument(
        "--publish",
        action="store_true",
        help="Stage a new dated RC4 release in this checkout",
    )
    args = parser.parse_args()
    old = verify() if CURRENT.exists() else None
    if not old:
        parser.error("A published RC4 baseline is required")
    baseline = RC4 / "releases" / old["asOf"]
    if args.bootstrap:
        if args.publish or args.through.isoformat() != old["asOf"] or not args.source.is_dir():
            parser.error("Bootstrap uses historical data through the current cutoff without publishing")
    else:
        if args.through.isoformat() <= old["asOf"] or not args.source.is_file():
            parser.error("Routine updates require a reconciled JSON batch advancing the cutoff")
        if not args.calendar:
            parser.error("Supply --calendar for routine updates")
        reconcile(args.source, args.calendar)
        if old.get("checkpointSha256") and digest(args.checkpoint) != old["checkpointSha256"]:
            raise ValueError("Checkpoint checksum differs from the current release")
    subprocess.run(
        [
            sys.executable,
            str(RC4 / "run.py"),
            str(args.source),
            str(args.out),
            "--through",
            args.through.isoformat(),
            *(["--resume", str(args.checkpoint), "--baseline", str(baseline)] if args.checkpoint else []),
        ],
        check=True,
    )
    if args.bootstrap:
        sys.path.insert(0, str(RC4))
        from checkpoint import read_checkpoint, verify_prices
        from run import limits, load_band_policy
        meta, arrays = read_checkpoint(args.out / "checkpoint.npz")
        verify_prices(meta, arrays, baseline, limits, load_band_policy(ROOT / "config/publication-v3.json"))
        print("Bootstrap matches the published baseline. Preserve checkpoint.npz privately.")
    if args.publish:
        publish(args.out, old)


if __name__ == "__main__":
    main()

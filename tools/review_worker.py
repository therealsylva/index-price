#!/usr/bin/env python3
"""Prepare one BlackBook football index review PR from a reconciled input batch.

Run from a dedicated clone with Python 3.11+, Node 22+, Git, and (for
--open-pr) an authenticated gh CLI. Keep the sealed calibration archive,
provider JSON and batch input outside the checkout. No provider polling or
live publishing is performed here. A scheduler may invoke this only after
its approved feed has supplied a complete, reconciled batch.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from state_io import release_date

REPO = "therealsylva/index-price"
REPO_URL = "https://github.com/" + REPO + ".git"
REVIEW_BRANCH = "automation/index-price-review"
ROOT = Path(__file__).resolve().parents[1]


def run(cwd: Path, *argv: str) -> str:
    return subprocess.check_output(argv, cwd=cwd, text=True).strip()


def execute(cwd: Path, *argv: str) -> None:
    subprocess.run(argv, cwd=cwd, check=True)


def timestamp(value: str) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("expected a UTC timestamp ending in Z")
    return datetime.fromisoformat(value)


def candidate_paths(paths: list[str], day: str) -> None:
    if not {"football/current.json", "state/current.json"}.issubset(paths):
        raise ValueError("the candidate did not advance both canonical pointers")
    scopes = tuple(f"{directory}/{day}/" for directory in ("football", "state", "updates"))
    for name in paths:
        if name not in {"football/current.json", "state/current.json"} and not name.startswith(scopes):
            raise ValueError("unexpected changed path: " + name)


def validate_batch(batch: dict, pointer: dict, *, publication_date: str | None = None,
                   now: datetime | None = None) -> str:
    if batch.get("schema") != "blackbook.index.update-batch.v1" or batch.get("provider") != "fotmob":
        raise ValueError("expected the existing v1 FotMob-compatible batch format")
    start, end = timestamp(batch["from"]), timestamp(batch["asOf"])
    if start != timestamp(pointer["asOf"]):
        raise ValueError("stale batch: reconcile it from the current main checkpoint")
    if not start < end <= (now if now is not None else datetime.now(timezone.utc)):
        raise ValueError("batch cutoff must advance the checkpoint and not be in the future")
    day = release_date(end.isoformat(timespec="microseconds").replace("+00:00", "Z"), publication_date)
    if day <= pointer["publication"]:
        raise ValueError("the repo currently permits one immutable publication per UTC date")
    ids = batch["expectedMatchIds"]
    if (not isinstance(ids, list) or not ids
            or any(not isinstance(i, str) or not re.fullmatch(r"fotmob:[0-9]+", i) for i in ids)
            or len(ids) != len(set(ids))):
        raise ValueError("expected a nonempty list of unique FotMob match IDs")
    return day


def updater_flags(cwd: Path, batch: dict, baseline_mode: str,
                  publication_date: str | None = None) -> tuple[str, ...]:
    """Require the canonical updater to support every explicitly selected mode."""
    flags = []
    if any(timestamp(batch[key]).time() != datetime.min.time() for key in ("from", "asOf")):
        flags.append("--allow-intraday")
    if baseline_mode == "prior-matches":
        flags.append("--use-prior-baselines")
    elif baseline_mode != "standard":
        raise ValueError("unknown baseline mode")
    if publication_date is not None:
        flags.append("--publication-date")
    if flags:
        help_text = run(cwd, sys.executable, "tools/update.py", "--help")
        for flag in flags:
            if not re.search(rf"(?<![\w-]){re.escape(flag)}(?![\w-])", help_text):
                option = {"--allow-intraday": "an intraday checkpoint",
                          "--use-prior-baselines": "verified prior-match baselines",
                          "--publication-date": "an explicit publication date"}[flag]
                raise ValueError(f"canonical updater does not support {option}")
    if publication_date is not None:
        flags.append(publication_date)
    return tuple(flags)


def verify_completed_inputs(directory: Path, batch: dict) -> None:
    """Treat independently reconciled fixture IDs as mandatory, even if still live."""
    expected = set(batch["expectedMatchIds"])
    start, end = timestamp(batch["from"]), timestamp(batch["asOf"])
    finished = set()
    for path in sorted(directory.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        general = payload.get("general") or {}
        match_id = "fotmob:" + str(general.get("matchId"))
        if match_id not in expected:
            continue
        if match_id in finished:
            raise ValueError(f"duplicate payload for {match_id}")
        if general.get("finished") is not True:
            raise ValueError(f"expected fixture {match_id} is not confirmed finished")
        kickoff = datetime.fromisoformat(general["matchTimeUTCDate"])
        if kickoff.tzinfo is None or not start <= kickoff < end:
            raise ValueError(f"expected fixture {match_id} is outside the kickoff window")
        finished.add(match_id)
    if finished != expected:
        raise ValueError("missing completed fixture payloads: " + ", ".join(sorted(expected - finished)))


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__)
    for flag in ("batch", "matches", "archive-root"):
        args.add_argument("--" + flag, type=Path, required=True)
    args.add_argument("--baseline-mode", choices=("standard", "prior-matches"), required=True,
                      help="explicitly select the approved comparison population for this batch")
    args.add_argument("--publication-date", help="explicit immutable label; next UTC day only for an intraday cutoff")
    args.add_argument("--open-pr", action="store_true", help="open a draft PR, never merge")
    opts = args.parse_args()
    batch_path, matches, archive = (p.resolve(strict=True) for p in
                                    (opts.batch, opts.matches, opts.archive_root))
    if not batch_path.is_file() or not matches.is_dir() or not archive.is_dir():
        raise ValueError("expected a manifest file, match directory and archive directory")
    if any(p.is_relative_to(ROOT) for p in (batch_path, matches, archive)):
        raise ValueError("all source inputs must stay outside the checkout")
    if run(ROOT, "git", "remote", "get-url", "origin") not in {
        REPO_URL, REPO_URL.removesuffix(".git"), f"git@github.com:{REPO}.git",
    }:
        raise ValueError("origin is not the canonical BlackBook index-price repository")
    batch = json.loads(batch_path.read_text(encoding="utf-8"))
    execute(ROOT, "git", "fetch", "--no-tags", REPO_URL, "refs/heads/main")
    base = run(ROOT, "git", "rev-parse", "FETCH_HEAD")
    ref = "refs/heads/" + REVIEW_BRANCH
    if opts.open_pr:
        execute(ROOT, "gh", "auth", "status", "--hostname", "github.com")
        if run(ROOT, "git", "ls-remote", "--heads", REPO_URL, ref):
            raise ValueError("review branch already exists; inspect its PR before another batch")
    with tempfile.TemporaryDirectory(prefix="blackbook-index-review-") as temp:
        checkout = Path(temp) / "checkout"
        execute(ROOT, "git", "worktree", "add", "--detach", str(checkout), base)
        try:
            pointer = json.loads((checkout / "football/current.json").read_text(encoding="utf-8"))
            day = validate_batch(batch, pointer, publication_date=opts.publication_date)
            for directory in ("football", "state", "updates"):
                if (checkout / directory / day).exists():
                    raise ValueError(f"immutable release already exists: {directory}/{day}")
            verify_completed_inputs(matches, batch)
            update = (sys.executable, "tools/update.py", "--batch", str(batch_path),
                      "--matches", str(matches), "--archive-root", str(archive),
                      *updater_flags(checkout, batch, opts.baseline_mode,
                                     day if opts.publication_date is not None else None))
            print(f"Publication date: {day}; effective cutoff: {batch['asOf']}; "
                  f"comparison baseline mode: {opts.baseline_mode}", flush=True)
            execute(checkout, *update, "--dry-run")
            if not opts.open_pr:
                print("Dry run passed. No branch, PR or deployment was created.")
                return
            execute(checkout, *update)
            for directory in ("football", "state"):
                result = json.loads((checkout / directory / "current.json").read_text(encoding="utf-8"))
                if result["publication"] != day or timestamp(result["asOf"]) != timestamp(batch["asOf"]):
                    raise ValueError(f"{directory} pointer does not match the verified label and cutoff")
            execute(checkout, "git", "add", "--", "football/current.json", "state/current.json",
                    "football/" + day, "state/" + day, "updates/" + day)
            candidate_paths(run(checkout, "git", "diff", "--cached", "--name-only").splitlines(), day)
            if run(checkout, "git", "diff", "--name-only") or run(
                checkout, "git", "ls-files", "--others", "--exclude-standard"
            ):
                raise ValueError("unstaged candidate changes; refusing to open a PR")
            execute(checkout, "npm", "test")
            main = run(checkout, "git", "ls-remote", REPO_URL, "refs/heads/main").split()
            if not main or main[0] != base:
                raise ValueError("main advanced during verification; re-reconcile the batch")
            title = f"Review football index {day} through {batch['asOf']}"
            execute(checkout, "git", "commit", "-m", title)
            # Empty expected SHA is a create-only lease: never overwrite a review branch.
            execute(checkout, "git", "push", f"--force-with-lease={ref}:", REPO_URL, f"HEAD:{ref}")
            execute(checkout, "gh", "pr", "create", "--repo", REPO, "--base", "main",
                    "--head", REVIEW_BRANCH, "--draft", "--title", title, "--body",
                    f"**PR only.** No merge or production publish. "
                    f"Verified {len(batch['expectedMatchIds'])} declared completed matches. "
                    f"Comparison baseline mode: `{opts.baseline_mode}`. "
                    f"Review the audit under `updates/{day}/`.")
        finally:
            execute(ROOT, "git", "worktree", "remove", "--force", str(checkout))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Index review worker stopped: {exc}")

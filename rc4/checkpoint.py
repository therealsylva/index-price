"""Private, versioned RC4 calculator checkpoint. Never deserialize pickle."""

import csv
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
VERSION = 1


def fingerprint():
    h = hashlib.sha256()
    for name in ("model.py", "source.py", "run.py", "batch.py", "checkpoint.py"):
        h.update((ROOT / name).read_bytes())
    h.update((ROOT.parent / "config/publication-v3.json").read_bytes())
    return h.hexdigest()


def write_checkpoint(path, meta, arrays):
    meta = dict(meta, version=VERSION, engine=fingerprint())
    if len(set(meta["match_ids"])) != meta["games"]:
        raise ValueError("Duplicate or missing checkpoint match IDs")
    tmp = path.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, metadata=np.asarray(json.dumps(meta)), **arrays)
    tmp.replace(path)


def read_checkpoint(path):
    with np.load(path, allow_pickle=False) as f:
        meta = json.loads(str(f["metadata"].item()))
        arrays = {k: f[k] for k in f.files if k != "metadata"}
    if meta["version"] != VERSION or meta["engine"] != fingerprint():
        raise ValueError("Checkpoint schema or engine changed; bootstrap again")
    if len(set(meta["match_ids"])) != meta["games"]:
        raise ValueError("Invalid checkpoint match IDs")
    if len(dict(meta["names"])) != len(meta["names"]):
        raise ValueError("Duplicate checkpoint entity")
    for k, v in arrays.items():
        if v.dtype.kind in "fc" and not np.isfinite(v).all():
            raise ValueError(f"Nonfinite checkpoint field: {k}")
    return meta, arrays


def restore_arrays(arrays, targets, count):
    for name, target in targets.items():
        source = arrays[name]
        if source.shape != (count, *target.shape[1:]) or source.dtype != target.dtype:
            raise ValueError(f"Incompatible checkpoint array: {name}")
        target[:count] = source


def verify_prices(meta, arrays, baseline, limits, policy):
    """Reject state that does not exactly reproduce the approved public snapshot."""
    summary = json.loads((baseline / "summary.json").read_text())
    for field in ("first", "last", "games", "clubs", "players", "counts", "seasons", "europe_sep_oct"):
        if meta[field] != summary[field]:
            raise ValueError(f"Checkpoint differs from published summary: {field}")
    with gzip.open(baseline / "prices.csv.gz", "rt") as f:
        rows = {r["entity_id"]: r for r in csv.DictReader(f)}
    seen = set()
    from datetime import date
    from model import CLUB
    for i, (key, _) in enumerate(meta["names"]):
        if not arrays["num"][i]:
            continue
        row = rows[key]
        ref = int(arrays["value"][i])
        lo, hi = limits(ref, int(arrays["change"][i]), arrays["last_role"][i] == CLUB,
                        arrays["last_profile"][i], policy)
        expected = (ref, lo, hi)
        actual = tuple(round(float(row[k]) * 1e6) for k in ("reference", "lower", "upper"))
        if expected != actual or row["last_played"] != str(date.fromordinal(int(arrays["last"][i]))):
            raise ValueError(f"Checkpoint does not reproduce published price: {key}")
        seen.add(key)
    if seen != rows.keys():
        raise ValueError("Checkpoint entity set differs from publication")

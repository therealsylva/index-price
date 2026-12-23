import csv
import gzip
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import rc4_shadow as shadow


class ShadowTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.since = date(2026, 12, 11)
        self.through = date(2026, 12, 12)
        self.old = ("1", str(self.since), "EPL", "A", "B", "1", "0")
        self.new = ("2", str(self.through), "EPL", "C", "D", "2", "1")
        self.fixture_file("before", [(*self.old, "1")])
        self.fixture_file("expected", [self.new], expected=True)

    def fixture_file(self, name, rows, expected=False):
        path = self.root / name
        with path.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(shadow.MATCH if expected else (*shadow.MATCH, "both_full"))
            writer.writerows(rows)
        return path

    def reconcile(self, candidate):
        after = self.fixture_file("after", candidate)
        return shadow.reconcile(self.root / "before", after, self.root / "expected",
                                self.since, self.through)

    def test_complete_match(self):
        self.assertEqual(self.reconcile([(*self.old, "1"), (*self.new, "1")]), ["2"])

    def test_partial_match(self):
        with self.assertRaisesRegex(ValueError, "profiles incomplete"):
            self.reconcile([(*self.old, "1"), (*self.new, "0")])

    def test_missing_match(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            self.reconcile([(*self.old, "1")])

    def test_extra_match(self):
        with self.assertRaisesRegex(ValueError, "extra"):
            self.reconcile([(*self.old, "1"), (*self.new, "1"), ("3", *self.new[1:], "1")])

    def test_duplicate_match(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.reconcile([(*self.old, "1"), (*self.new, "1"), (*self.new, "1")])

    def test_score_disagreement(self):
        with self.assertRaisesRegex(ValueError, "details disagree"):
            self.reconcile([(*self.old, "1"), (*self.new[:-1], "0", "1")])

    def test_historical_correction(self):
        with self.assertRaisesRegex(ValueError, "Historical fixture change"):
            self.reconcile([(*self.old, "0"), (*self.new, "1")])

    def test_same_approved_roster_and_reversed_pair(self):
        current = TOOLS.parent / "rc4/releases/2026-12-11/markets.csv"
        self.assertEqual(len(shadow.deltas(current, current)), 37)
        altered = self.root / "markets.csv"
        altered.write_text(current.read_text().replace("LMY/RAPH", "RAPH/LMY"))
        with self.assertRaisesRegex(ValueError, "pair orientation"):
            shadow.deltas(current, altered)

    def test_baseline_prices(self):
        release = self.root / "release"
        release.mkdir()
        for name in ("markets.csv", "summary.json"):
            (release / name).write_text("abc\n")
            (self.root / name).write_text("abc\n")
        header = ",".join(shadow.PRICE)
        line = "club:a,1000.0,950.0,1050.0,2026-12-11"
        with gzip.open(release / "prices.csv.gz", "wt") as f:
            f.write(f"{header}\n{line}\n")
        index = self.root / "index.csv"
        index.write_text(f"{header}\n{line}\n")
        shadow.reproduce(self.root, release)
        index.write_text(f"{header}\n{line.replace('950.0', '940.0')}\n")
        with self.assertRaisesRegex(ValueError, "entity prices or bands"):
            shadow.reproduce(self.root, release)

    def test_source_ambiguity(self):
        for name in shadow.TABLES:
            (self.root / f"{name}.parquet").touch()
        self.assertEqual(len(shadow.snapshot(self.root)), 3)
        (self.root / "opta_lineups.parquet").touch()
        with self.assertRaisesRegex(ValueError, "Exactly one"):
            shadow.snapshot(self.root)

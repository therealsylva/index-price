import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from review_worker import candidate_paths, updater_flags, validate_batch, verify_completed_inputs


class ReviewWorkerTest(unittest.TestCase):
    def setUp(self):
        self.pointer = {"asOf": "2026-08-26T00:00:00.000000Z", "publication": "2026-08-26"}
        self.batch = {
            "schema": "blackbook.index.update-batch.v1", "provider": "fotmob",
            "from": "2026-08-26T00:00:00Z", "asOf": "2026-08-27T00:00:00Z",
            "expectedMatchIds": ["fotmob:42"],
        }

    def test_accepts_normalized_utc_and_true_advance(self):
        self.assertEqual(validate_batch(self.batch, self.pointer), "2026-08-27")

    def test_rejects_stale_checkpoint(self):
        self.batch["from"] = "2026-08-25T00:00:00Z"
        with self.assertRaisesRegex(ValueError, "stale"):
            validate_batch(self.batch, self.pointer)

    def test_rejects_same_publication_day(self):
        self.batch["asOf"] = "2026-08-26T15:30:00Z"
        with self.assertRaisesRegex(ValueError, "immutable"):
            validate_batch(self.batch, self.pointer)

    def test_rejects_duplicate_match_ids(self):
        self.batch["expectedMatchIds"] *= 2
        with self.assertRaisesRegex(ValueError, "unique"):
            validate_batch(self.batch, self.pointer)

    def test_rejects_future_cutoff(self):
        self.batch["asOf"] = "9999-01-01T00:00:00Z"
        with self.assertRaisesRegex(ValueError, "future"):
            validate_batch(self.batch, self.pointer)

    def test_rejects_unrelated_files(self):
        pointers = ["football/current.json", "state/current.json"]
        candidate_paths(pointers + ["updates/2026-08-27/batch.json"], "2026-08-27")
        with self.assertRaisesRegex(ValueError, "unexpected"):
            candidate_paths(pointers + ["tools/update.py"], "2026-08-27")
        with self.assertRaisesRegex(ValueError, "both"):
            candidate_paths(pointers[:1], "2026-08-27")

    def test_intraday_checkpoint_to_midnight(self):
        self.pointer = {"asOf": "2026-12-08T20:00:00.000000Z", "publication": "2026-12-08"}
        self.batch.update({"from": "2026-12-08T20:00:00Z", "asOf": "2026-12-09T00:00:00Z"})
        now = datetime(2026, 12, 9, 0, 1, tzinfo=timezone.utc)
        self.assertEqual(validate_batch(self.batch, self.pointer, now=now), "2026-12-09")
        with patch("review_worker.run", return_value="  --allow-intraday  Allow non-midnight UTC"):
            self.assertEqual(updater_flags(Path("."), self.batch, "standard"), ("--allow-intraday",))
        with patch("review_worker.run", return_value="  --dry-run"):
            with self.assertRaisesRegex(ValueError, "does not support"):
                updater_flags(Path("."), self.batch, "standard")

    def test_midnight_batch_does_not_probe_for_flag(self):
        with patch("review_worker.run") as run:
            self.assertEqual(updater_flags(Path("."), self.batch, "standard"), ())
            run.assert_not_called()

    def test_unresolved_or_missing_fixture_holds_cutoff(self):
        self.batch.update({"from": "2026-12-08T20:00:00Z", "asOf": "2026-12-09T00:00:00Z"})
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "42.json"
            general = {"matchId": 42, "matchTimeUTCDate": "2026-12-08T23:50:00Z", "finished": False}
            path.write_text(json.dumps({"general": general}))
            with self.assertRaisesRegex(ValueError, "not confirmed finished"):
                verify_completed_inputs(root, self.batch)
            path.unlink()
            with self.assertRaisesRegex(ValueError, "missing completed fixture"):
                verify_completed_inputs(root, self.batch)
            general["finished"] = True
            path.write_text(json.dumps({"general": general}))
            verify_completed_inputs(root, self.batch)
            (root / "copy.json").write_text(path.read_text())
            with self.assertRaisesRegex(ValueError, "duplicate payload"):
                verify_completed_inputs(root, self.batch)

    def test_prior_baseline_selected_for_intraday_successor(self):
        self.batch.update({"from": "2026-12-08T20:00:00Z", "asOf": "2026-12-09T00:00:00Z"})
        help_text = "  --allow-intraday   --use-prior-baselines "
        with patch("review_worker.run", return_value=help_text) as probe:
            self.assertEqual(updater_flags(Path("."), self.batch, "prior-matches"),
                             ("--allow-intraday", "--use-prior-baselines"))
            probe.assert_called_once()
        with patch("review_worker.run", return_value="  --allow-intraday --use-prior-baselines-extra"):
            with self.assertRaisesRegex(ValueError, "prior-match baselines"):
                updater_flags(Path("."), self.batch, "prior-matches")

    def test_prior_baseline_selected_for_midnight_batch(self):
        with patch("review_worker.run", return_value="  --use-prior-baselines"):
            self.assertEqual(updater_flags(Path("."), self.batch, "prior-matches"),
                             ("--use-prior-baselines",))


    def test_accepted_december_release_shape_requires_explicit_next_label(self):
        self.pointer = {"asOf": "2026-12-09T00:00:00.000000Z", "publication": "2026-12-09"}
        self.batch.update({"from": "2026-12-09T00:00:00Z", "asOf": "2026-12-09T22:04:00Z"})
        now = datetime(2026, 12, 9, 22, 5, tzinfo=timezone.utc)
        with self.assertRaisesRegex(ValueError, "immutable"):
            validate_batch(self.batch, self.pointer, now=now)
        self.assertEqual(validate_batch(self.batch, self.pointer, publication_date="2026-12-10",
                                        now=now), "2026-12-10")
        help_text = "--allow-intraday --use-prior-baselines --publication-date PUBLICATION_DATE"
        with patch("review_worker.run", return_value=help_text):
            self.assertEqual(updater_flags(Path("."), self.batch, "prior-matches", "2026-12-10"),
                             ("--allow-intraday", "--use-prior-baselines",
                              "--publication-date", "2026-12-10"))
        with patch("review_worker.run", return_value=help_text.split(" --publication-date")[0]):
            with self.assertRaisesRegex(ValueError, "explicit publication date"):
                updater_flags(Path("."), self.batch, "prior-matches", "2026-12-10")

    def test_successor_of_december_intraday_publication_and_no_replay(self):
        self.pointer = {"asOf": "2026-12-09T22:04:00.000000Z", "publication": "2026-12-10"}
        self.batch.update({"from": "2026-12-09T00:00:00Z", "asOf": "2026-12-09T22:04:00Z"})
        now = datetime(2026, 12, 11, 0, 1, tzinfo=timezone.utc)
        with self.assertRaisesRegex(ValueError, "stale"):
            validate_batch(self.batch, self.pointer, publication_date="2026-12-10", now=now)
        self.batch.update({"from": self.pointer["asOf"], "asOf": "2026-12-10T17:00:00Z"})
        with self.assertRaisesRegex(ValueError, "immutable"):
            validate_batch(self.batch, self.pointer, now=now)
        self.batch["asOf"] = "2026-12-11T00:00:00Z"
        self.assertEqual(validate_batch(self.batch, self.pointer, now=now), "2026-12-11")
        with self.assertRaisesRegex(ValueError, "publication date"):
            validate_batch(self.batch, self.pointer, publication_date="2026-12-12", now=now)

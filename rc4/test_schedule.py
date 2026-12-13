import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from update import reconcile
from fotmob import profile


class Schedule(unittest.TestCase):
    def test_reconciliation(self):
        with tempfile.TemporaryDirectory() as tmp:
            batch, calendar = Path(tmp) / "batch", Path(tmp) / "schedule"
            match = dict(match_id="a", date="2026-12-12", competition="EPL",
                         home=dict(id="1", goals=1), away=dict(id="2", goals=0))
            window = {"from": "2026-12-11", "through": "2026-12-12"}
            calendar.write_text(json.dumps(dict(window, matches=[match])))
            batch.write_text(json.dumps(dict(window, fixtures=[match])))
            reconcile(batch, calendar)
            match["away"]["goals"] = 2
            for fixtures in ([], [match]):
                batch.write_text(json.dumps(dict(window, fixtures=fixtures)))
                with self.assertRaises(ValueError):
                    reconcile(batch, calendar)

    def test_missing_is_distinct_from_zero(self):
        player = {"isGoalkeeper": False, "stats": [{"stats": {
            "Minutes played": {"stat": {"value": 90}},
            "Goals": {"stat": {"value": 0}},
            "Accurate passes": {"stat": {"value": 8, "total": 10}}}}]}
        minutes, stats = profile(player)
        self.assertEqual((minutes, stats["goals"], stats["totalPass"]), (90, 0, 10))
        self.assertIsNone(stats["duelWon"])


if __name__ == "__main__":
    unittest.main()

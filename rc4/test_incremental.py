import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rc4"))
from checkpoint import write_checkpoint, read_checkpoint, restore_arrays
from model import Forecast, CLUB
from source import COMPETITIONS, FIELDS


class IncrementalRC4(unittest.TestCase):
    def test_forecast_split_equivalence_and_new_entity(self):
        attrs = ("last", "minutes", "total", "trials", "form", "recent", "support")
        full = Forecast(2, len(COMPETITIONS))
        roles = np.array([CLUB, CLUB])
        ids = np.arange(2)
        leagues = np.zeros(2, dtype=int)
        venues = np.array([0, 1])
        mins = np.array([90., 90.])
        raw = np.ones((2, len(FIELDS)))
        goals = np.array([1, 0])
        def evaluate(model, day):
            return model.evaluate(day, ids, roles, leagues, venues, ids, goals, mins, raw)
        for day in range(730000, 730130):
            evaluate(full, day)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "checkpoint.npz"
            meta = dict(names=[["club:a", "A"], ["club:b", "B"]], games=1,
                        match_ids=["fixture"], month=full.month, rho=float(full.rho))
            data = {k: getattr(full, k) for k in attrs}
            data.update(pool=full.pool, samples=np.asarray(full.samples))
            write_checkpoint(path, meta, data)
            saved, arrays = read_checkpoint(path)
            resumed = Forecast(3, len(COMPETITIONS))
            restore_arrays(arrays, {k: getattr(resumed, k) for k in attrs}, 2)
            resumed.pool[:] = arrays["pool"]
            resumed.samples = arrays["samples"].tolist()
            resumed.month, resumed.rho = saved["month"], saved["rho"]
            for day in (730130, 730135, 730160):
                for a, b in zip(evaluate(full, day), evaluate(resumed, day)):
                    np.testing.assert_array_equal(a, b)
                for k in attrs:
                    np.testing.assert_array_equal(getattr(full, k), getattr(resumed, k)[:2])
                np.testing.assert_array_equal(full.pool, resumed.pool)
            self.assertEqual(resumed.last[2], -1)
            self.assertEqual(resumed.minutes[2], 0)
            self.assertEqual(full.samples, resumed.samples)


if __name__ == "__main__":
    unittest.main()

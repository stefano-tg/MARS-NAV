import csv
import json
import unittest
from hashlib import sha256

import numpy as np
from rasterio.transform import from_origin

from backend.app.routing.engine import calculate_route
from scripts.ctx_direction import DOCS, arrival, flags, gradients, project, summary
from scripts.ctx_direction_replan import make_filter


def plane(east, north):
    t = from_origin(100, 200, 2, 3)
    r, c = np.indices((4, 5))
    z = east * (100 + (c + 0.5) * 2) + north * (200 - (r + 0.5) * 3)
    return {
        "rows": 4,
        "cols": 5,
        "dem": z,
        "transform": t,
        "angle": np.full(z.shape, np.degrees(np.arctan(np.hypot(east, north)))),
    }


class TestDirection(unittest.TestCase):
    def test_signed_angles_and_reversal(self):
        gx, gy = gradients(plane(0.15, 0.20))
        np.testing.assert_allclose(gx, 0.15)
        np.testing.assert_allclose(gy, 0.20)
        g = [gx[1, 1], gy[1, 1]]
        east = project(g, [1, 0])
        np.testing.assert_allclose(east, np.degrees(np.arctan([0.25, 0.15, 0.2])))
        np.testing.assert_allclose(project(g, [-1, 0]), east * [1, -1, -1])
        np.testing.assert_allclose(project(g, [0, 1]), east[[0, 2, 1]] * [1, 1, -1])
        np.testing.assert_allclose(
            project(g, [3, 4]), [east[0], east[0], 0], atol=1e-10
        )

    def test_thresholds_and_combined_slope(self):
        self.assertEqual(flags([16, 12, -12]), "within")
        self.assertEqual(flags([16, 12.1, -12.1]), "LT")
        theta = project([0.2, 0.2], [1, 0])
        self.assertGreater(theta[0], 15)
        self.assertEqual(flags(theta), "within")
        with self.assertRaises(ValueError):
            project([1, 0], [0, 0])
        with self.assertRaises(ValueError):
            project([0, np.nan], [1, 0])

    def test_arrival_distance_not_vertex_count(self):
        path = np.array([[0.0, 0.0], [0.0, 0.0], [4.0, 0.0], [4.0, 3.0], [4.0, 3.0]])
        length, v = arrival(path, 5)
        self.assertEqual(length, 5)
        np.testing.assert_allclose(v, [2, 3])
        self.assertEqual(arrival(path, 20)[0], 7)
        self.assertIsNone(arrival(path[:2], 20)[1])
        self.assertIsNone(arrival(np.array([[1.0, 0.0], [0.0, 0.0], [1.0, 0.0]]), 2)[1])

    def test_discontinuities_and_unknown_terrain(self):
        g = plane(0, 0.25)
        gx, gy = gradients(g)
        gx[0, 0] = np.nan
        a = np.array([[100.5, 198.0], [104.0, 198.0]])
        b = np.array([[108.0, 195.0], [108.0, 192.0]])
        s = summary([a, b], g, (gx, gy))
        self.assertAlmostEqual(s["length_m"], 6.5)
        self.assertAlmostEqual(s["unknown_m"], 1.5)
        self.assertAlmostEqual(s["transverse_gt12_m"], 2)
        self.assertAlmostEqual(s["long_gt12_m"], 3)
        for key, value in summary([b[::-1], a[::-1]], g, (gx, gy)).items():
            if isinstance(value, float):
                self.assertAlmostEqual(value, s[key])

    def test_filter_checks_both_ends_both_axes(self):
        g = plane(0, 0)
        gx, gy = gradients(g)
        gy[1, 1] = 0.18
        f = make_filter(g, (gx, gy), 8)
        self.assertFalse(f(1, 0, 1, 1))
        self.assertFalse(f(1, 1, 1, 0))
        self.assertTrue(f(0, 1, 1, 1))
        self.assertTrue(make_filter(g, (gx, gy), 12)(1, 0, 1, 1))
        gy[1, 1] = np.nan
        self.assertFalse(make_filter(g, (gx, gy), 12)(1, 1, 0, 1))

    def test_filter_does_not_override_existing_veto(self):
        risk = np.ones((1, 2), dtype=int)
        dem = np.zeros((1, 2))

        def run(model, gate):
            return calculate_route(
                risk,
                dem,
                (0, 0),
                (0, 1),
                1,
                1,
                cost_model=model,
                step_filter=gate,
                max_abs_grade=0.2,
            )

        with self.assertRaises(ValueError):
            run("v9", lambda *_: True)
        self.assertEqual(run("scientific", None).distance_m, 1)
        with self.assertRaises(RuntimeError):
            run("scientific", lambda *_: False)
        dem[0, 1] = 1.0
        with self.assertRaises(RuntimeError):
            run("scientific", lambda *_: True)
        risk[0, 1] = 4
        with self.assertRaises(ValueError):
            run("scientific", lambda *_: True)


class TestJezeroDirection(unittest.TestCase):
    def test_points_and_full_arc(self):
        with (DOCS / "direction_points.csv").open(encoding="utf-8", newline="") as f:
            pts = list(csv.DictReader(f))
        self.assertEqual(len(pts), 48)
        self.assertEqual(len({(p["row20"], p["col20"]) for p in pts}), 31)
        self.assertEqual([p["sol"] for p in pts if not p["long_deg_20"]], ["1279"])
        self.assertEqual(
            [p["sol"] for p in pts if p["screen_20"] == "within"], ["1150"]
        )
        full = [p for p in pts if float(p["arc_m_20"]) == 20]
        self.assertEqual(len(full), 27)
        self.assertFalse(any(p["screen_20"] == "within" for p in full))

    def test_length_partition_and_consistency(self):
        data = json.loads((DOCS / "direction.json").read_bytes())
        for row in data["jpl"].values():
            for method in ("edges", "centered20"):
                entry = row[method]
                self.assertAlmostEqual(entry["unknown_m"], 0.0)
                self.assertAlmostEqual(
                    entry["maximum_gt15_m"],
                    sum(v for k, v in entry.items() if k.startswith("outside15_")),
                )
            self.assertAlmostEqual(
                row["edges"]["length_m"], row["centered20"]["length_m"]
            )
        trials = json.loads((DOCS / "direction_replan.json").read_bytes())
        for key, trial in trials.items():
            self.assertAlmostEqual(
                trial["control"]["length_m"], data["plans"][key]["20m"]["length_m"]
            )
            for limit in [8, 12]:
                f = trial[f"cross_{limit}"]
                if f["status"] == "no_path":
                    continue
                self.assertEqual(
                    sha256(
                        json.dumps(f["path"], separators=(",", ":")).encode()
                    ).hexdigest(),
                    f["path_hash"],
                )
                self.assertLessEqual(f["transverse"]["abs_max_deg"], limit + 1e-6)
                self.assertLessEqual(f["longitudinal"]["abs_max_deg"], 12 + 1e-6)
                self.assertLessEqual(f["max_secant_deg"], 12 + 1e-6)
                self.assertEqual(f["maximum_gt15_m"], 0)
                self.assertGreaterEqual(f["cost"] + 1e-6, trial["control"]["cost"])

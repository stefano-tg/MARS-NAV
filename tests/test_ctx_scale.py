import csv
import json
import unittest
from pathlib import Path

import numpy as np
from rasterio.transform import from_origin

from scripts.ctx_scale import (
    NATIVE,
    RAW,
    V9,
    common_areas,
    describe,
    replan,
    trace_stats,
    transitions,
)

DOCS = Path(__file__).resolve().parents[1] / "docs" / "experiments"


def grid():
    return {
        "transform": from_origin(0, 10, 10, 10),
        "rows": 1,
        "cols": 3,
        "angle": np.array([[5.0, np.nan, 17.0]]),
        "risk": np.array([[1, 0, 4]]),
        "dem": np.array([[1.0, np.nan, 1.0]]),
    }


class TestScaleControls(unittest.TestCase):
    def test_overlap_fraction_not_integer_blocks(self):
        coarse = np.array([[15.0, 16.0]])
        fine = np.array([[np.nan, 0.0, 12.0]])
        weights = common_areas(coarse, fine)
        np.testing.assert_allclose(weights, [[0.5, 1.5]])
        out = describe(coarse, weights)
        self.assertEqual(out["above_15_pct"], 75.0)
        self.assertEqual(out["p95_deg"], 16.0)
        self.assertEqual(out["histogram_pct"][14:16], [25.0, 75.0])
        with self.assertRaises(ValueError):
            common_areas(np.array([[np.nan]]), fine)

    def test_disjoint_paths_and_unknown_length(self):
        left = np.array([[2.0, 5.0], [7.0, 5.0]])
        right = np.array([[20.0, 5.0], [25.0, 5.0]])
        result = trace_stats([left, right], grid())
        self.assertEqual(result["class_pct"], [0.0, 50.0, 0.0, 0.0, 50.0])
        self.assertEqual(result["length_m"], 10.0)
        self.assertEqual(result["p95_deg"], 17.0)
        both = trace_stats([np.array([[5.0, 5.0], [25.0, 5.0]])], grid())
        self.assertEqual(both["unknown_m"], 10.0)
        self.assertEqual(both["class_pct"], [50.0, 25.0, 0.0, 0.0, 25.0])
        with self.assertRaises(ValueError):
            trace_stats([np.array([[-1.0, 5.0], [1.0, 5.0]])], grid())

    def test_no_relocation(self):
        for x, status in [
            (5, "same_cell"),
            (15, "blocked_endpoint"),
            (25, "blocked_endpoint"),
        ]:
            out = replan(np.array([[1.0, 5.0], [x, 5.0]]), {"test": grid()})["test"]
            self.assertEqual(out["status"], status)
            self.assertEqual(out["cells"][1], (0, x // 10))

    def test_transition_pairs(self):
        self.assertEqual(
            transitions([15, 17, 18, 3], [16, 15, 17, 4]),
            {"enter": 1, "leave": 1, "remain_restricted": 1, "neither": 1},
        )
        with self.assertRaises(ValueError):
            transitions([np.nan], [3.0])


class TestRecordedScale(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((DOCS / "scale.json").read_bytes())
        with (DOCS / "waypoints.csv").open(encoding="utf-8", newline="") as f:
            cls.points = list(csv.DictReader(f))

    def test_matching_support_and_fixed_paths(self):
        reference = json.loads((DOCS / "contrast.json").read_bytes())["cases"]
        for name, stats in self.data["fixed"].items():
            for row in stats.values():
                self.assertAlmostEqual(row["length_m"], stats[V9]["length_m"])
                self.assertAlmostEqual(sum(row["class_pct"]), 100.0)
                self.assertEqual(row["unknown_m"], 0.0)
            if name in reference:
                self.assertAlmostEqual(
                    stats[V9]["length_m"], reference[name]["jpl"]["projected_m"]
                )
                self.assertEqual(
                    self.data["replanned"][name][V9]["path"],
                    reference[name]["routes"]["science/equilibrada"]["path"],
                )
        for scale in self.data["region"].values():
            stats = scale["common_area"]
            self.assertAlmostEqual(sum(stats["histogram_pct"]), 100.0)
            self.assertAlmostEqual(
                sum(stats["histogram_pct"][15:]), stats["above_15_pct"]
            )

    def test_point_membership(self):
        self.assertEqual(len({x["rmc"] for x in self.points}), 557)
        blocked = {}
        for name in (V9, RAW, NATIVE):
            blocked[name] = {
                x["sol"] for x in self.points if float(x[name + "_deg"]) > 15
            }
            self.assertEqual(
                len(blocked[name]), self.data["points"]["restricted"][name]
            )
        self.assertEqual(blocked[V9] - blocked[NATIVE], {"1264", "1519"})
        self.assertIn("1478", blocked[V9] & blocked[NATIVE] & blocked[RAW])
        self.assertEqual(len(blocked[NATIVE] - blocked[V9]), 18)

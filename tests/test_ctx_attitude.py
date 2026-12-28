"""Synthetic geometry and regression checks for the PLACES comparison."""

import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.spatial.transform import Rotation

from scripts.ctx_attitude import (
    DOCS,
    SCALES,
    TARGETS,
    angles,
    normal_error,
    plane,
    rover_rows,
    stats,
    vectors,
    weights_for_cells,
    wrap,
)


class AttitudeTests(unittest.TestCase):
    def test_cardinal_signs(self):
        # Ground rises to the north. Facing east, the left side rises.
        heading = np.arange(4) * 90
        e = np.zeros(4)
        n = np.ones(4)
        expected = [[45, 0, 45], [0, 45, 45], [-45, 0, 45], [0, -45, 45]]
        np.testing.assert_allclose(plane(e, n, heading), expected, atol=1e-12)
        np.testing.assert_allclose(
            plane(n, e, heading), np.roll(expected, 1, axis=0), atol=1e-12
        )

    def test_compound_rotation_and_reversal(self):
        e, n, h = np.array([[0.4, 0, -0.6], [0.6, 0, 0.7], [30, 120, -161]])
        predicted = plane(e, n, h)
        p, r, t = np.radians(predicted.T)
        np.testing.assert_allclose(np.cos(p) * np.cos(r), np.cos(t), atol=1e-12)
        np.testing.assert_allclose(
            plane(e, n, h + 180), predicted * [-1, -1, 1], atol=1e-12
        )
        q = Rotation.from_euler(
            "ZYX", np.column_stack((h, predicted[:, :2])), degrees=True
        ).as_quat()
        np.testing.assert_allclose(normal_error(e, n, q), 0, atol=1e-12)

    def test_equal_tilts_can_face_opposite_sides(self):
        q = Rotation.from_euler("ZYX", [[0, 0, 15]], degrees=True).as_quat()
        np.testing.assert_allclose(
            normal_error(np.tan(np.radians([15])), np.zeros(1), q), [30]
        )

    def test_source_fields(self):
        self.assertEqual(wrap(359 - 1), -2)
        row = {
            "quat_s": 1,
            "quat_v1": 0,
            "quat_v2": 0,
            "quat_v3": 0,
            "yaw": 360,
            "pitch": 0,
            "roll": 0,
        }
        np.testing.assert_allclose(angles([row])[0], 0)
        with self.assertRaises(ValueError):
            angles([{**row, "pitch": 3}])
        for bad in ("NaN", "-9999", "inf"):
            with self.assertRaises(ValueError):
                vectors([{"roll": bad}], "roll")

    def test_pose_selection_and_duplicates(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "poses.csv"
            rows = "frame,site,drive,pose\nROVER,4,6,12\nROVER,4,6,8\nSITE,4,6,14\n"
            path.write_text(rows, encoding="utf-8")
            self.assertEqual(rover_rows(path, True)["4_6"]["pose"], "12")
            with self.assertRaises(ValueError):
                rover_rows(path, False)
            path.write_text(rows + "ROVER,4,6,8\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                rover_rows(path, True)

    def test_weights_and_undefined_correlation(self):
        weights = weights_for_cells([(1, 0), (1, 0), (1, 1)])
        x = np.array([[1] * 3, [1] * 3, [-3] * 3])
        m = stats(x, np.zeros_like(x), weights)["pitch"]
        self.assertEqual(m["mae_deg"], 2)
        self.assertEqual(m["bias_deg"], -1)
        self.assertAlmostEqual(m["rmse_deg"], np.sqrt(5))
        self.assertIsNone(m["pearson"])
        with self.assertRaises(ValueError):
            stats(x, x[:2])

    def test_public_results_from_rows(self):
        ref = json.loads((DOCS / "attitude.json").read_text(encoding="utf-8"))
        with (DOCS / "attitude.csv").open(encoding="utf-8", newline="") as src:
            rows = list(csv.DictReader(src))
        paired = [r for r in rows if r["status"] == "paired"]
        self.assertEqual((len(rows), len(paired)), (557, 551))
        self.assertEqual(
            [int(r["sol"]) for r in rows if r["status"] == "excluded"],
            [13, 2009, 2022, 2060, 2063, 2072],
        )
        self.assertEqual(sum(float(r["20m_tilt"]) > 15 for r in paired), 48)
        self.assertEqual(
            ref["scales"]["20m"]["above_15_deg"],
            {"both": 30, "terrain_only": 18, "chassis_only": 21, "neither": 482},
        )
        for scale in SCALES:
            above = ref["scales"][scale]["above_15_deg"]
            self.assertEqual(sum(above.values()), len(paired))
            self.assertEqual(
                above["both"],
                sum(
                    float(row[scale + "_tilt"]) > 15 and float(row["tilt"]) > 15
                    for row in paired
                ),
            )
            target = ref["scales"][scale]["primary"]
            self.assertEqual(target["n"], len(paired))
            for a in TARGETS:
                x, y = vectors(paired, f"{scale}_{a} {a}").T
                d = x - y
                actual = [
                    np.mean(abs(d)),
                    np.sqrt(np.mean(d**2)),
                    np.mean(d),
                    np.corrcoef(x, y)[0, 1],
                ]
                expected = [
                    target[a][k] for k in ("mae_deg", "rmse_deg", "bias_deg", "pearson")
                ]
                np.testing.assert_allclose(actual, expected, rtol=0, atol=1.1e-6)
        worst = max(paired, key=lambda r: float(r["20m_normal_error"]))
        self.assertEqual(
            (worst["sol"], worst["rmc"], worst["pose"]), ("1454", "71_56", "166")
        )
        self.assertLess(float(worst["20m_roll"]) * float(worst["roll"]), 0)
        self.assertLess(abs(float(worst["tilt"]) - float(worst["20m_tilt"])), 1)
        self.assertAlmostEqual(float(worst["20m_normal_error"]), 29.674797, places=5)

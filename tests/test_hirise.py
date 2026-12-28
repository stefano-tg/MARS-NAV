"""Scale, projection and coverage checks for the archived Jezero experiment."""

import csv
import json
import unittest

import numpy as np
import pyproj

from scripts.hirise_compare import aggregate, derivative, overlap, summarize
from scripts.hirise_windows import DOCS, ORIGIN, C, H, M, locate, positions


class TestHirise(unittest.TestCase):
    def test_independent_projection(self):
        rows = positions()
        for key, standard in (("places", 18.4663), ("trn", 0)):
            proj = pyproj.Proj(proj="eqc", lat_ts=standard, R=3396190)
            x0, y0 = ORIGIN[key]
            x, y = proj(
                [float(r["lon_e"]) for r in rows], [float(r["lat_pc"]) for r in rows]
            )
            ij = np.floor(np.column_stack((y0 - np.array(y), np.array(x) - x0)))
            np.testing.assert_array_equal(locate(rows, key), ij)

    def test_exact_overlap(self):
        w = overlap(np.array([0.5, 2, 3]), 0, 1, 3)
        np.testing.assert_allclose(w, [[1 / 3, 2 / 3, 0], [0, 0, 1]])
        with self.assertRaises(AssertionError):
            overlap(np.array([0, 4]), 0, 1, 3)

    def test_aggregation_and_signs(self):
        rows = [{"lon_e": 77.4, "lat_pc": 18.4}]
        ij = locate(rows, "trn")[0]
        coarse = np.floor(
            [(1143420 - 18.4 * M) / 20, (77.4 * M * C - 4329000) / 20]
        ).astype(int)
        y, x = np.mgrid[-H : H + 1, -H : H + 1]
        z = 0.4 * C * x - 0.2 * y
        np.testing.assert_allclose(derivative(z[None], C), [[0.4, 0.2]])
        block = aggregate(z, ij, coarse)
        np.testing.assert_allclose(
            derivative(block[None], 1) / 20, [[0.4, 0.2]], atol=3e-4
        )
        z[H, H] = np.nan
        self.assertTrue(np.isnan(aggregate(z, ij, coarse)[1, 1]))

    def test_invalid_center_or_neighbor(self):
        a = np.zeros((3, 3, 3))
        a[0, 1, 1] = np.nan
        a[1, 1, 2] = np.nan
        a[2, 0, 0] = np.nan
        result = derivative(a, 1)
        self.assertFalse(np.isfinite(result[0]).any())
        self.assertFalse(np.isfinite(result[1]).all())
        np.testing.assert_equal(result[2], 0)
        with self.assertRaises(ValueError):
            derivative(a, 1, dr=1)

    def test_strict_boundary(self):
        p = np.zeros((4, 3))
        o = p.copy()
        p[:, 2] = [15, 15, 16, 16]
        o[:, 2] = [15, 16, 15, 16]
        self.assertEqual(
            summarize(p, o, np.zeros(4))["above_15"],
            {"both": 1, "terrain_only": 1, "chassis_only": 1, "neither": 1},
        )

    def test_regression(self):
        data = json.loads((DOCS / "hirise.json").read_text(encoding="utf8"))

        def read(stem):
            with (DOCS / (stem + ".csv")).open(encoding="utf8", newline="") as f:
                return list(csv.DictReader(f))

        rows = read("hirise")
        focus = [r for r in rows if float(r["tilt"]) > 15 >= float(r["ctx"])]
        self.assertEqual(focus, read("hirise_21"))
        common = [r for r in rows if all(r[k] for k in ("trn", "trn20", "places"))]
        self.assertEqual((len(rows), len(common), len(focus)), (551, 481, 21))
        self.assertTrue(all(r in common for r in focus))
        self.assertEqual(sum(float(r["trn"]) > 15 for r in focus), 16)
        self.assertEqual(sum(0 < int(r["above_of_9"]) < 9 for r in focus), 9)
        self.assertEqual(
            [int(r["sol"]) for r in focus if float(r["trn"]) <= 15],
            [456, 795, 1142, 1519, 1601],
        )
        for group, subset in (("common", common), ("focus", focus)):
            for key in ("trn", "trn20", "ctx", "places"):
                mean = sum(abs(float(r[key]) - float(r["tilt"])) for r in subset) / len(
                    subset
                )
                metrics = data["groups"][group][key]
                self.assertEqual(metrics["n"], len(subset))
                self.assertAlmostEqual(mean, metrics["tilt"]["mae_deg"], delta=1e-6)

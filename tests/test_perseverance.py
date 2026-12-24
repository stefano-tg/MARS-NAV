import unittest
from types import SimpleNamespace

import numpy as np
from affine import Affine

from scripts.compare_perseverance import Curve, cell, centers, chain, overlay, terrain


class ContrastTests(unittest.TestCase):
    def setUp(self):
        self.grid = {
            "rows": 2,
            "cols": 3,
            "transform": Affine(10, 0, 100, 0, -10, 200),
            "risk": np.array([[1, 4, 2], [1, 1, 1]]),
        }
        self.geo = SimpleNamespace(
            ids=np.zeros((2, 3), int), labels={}, aeb=np.zeros((2, 3), bool)
        )

    def test_final_rmc_uses_sol_and_order(self):
        points = {
            "features": [
                {"properties": {"RMC": rmc, "sol": sol, "final": final}}
                for rmc, sol, final in [
                    ("A", 1, "y"),
                    ("X", 2, "n"),
                    ("B", 3, "y"),
                    ("C", 5, "y"),
                ]
            ]
        }

        def drive(a, b, sol):
            return {
                "properties": {"fromRMC": a, "toRMC": b, "sol": sol},
                "geometry": {"type": "LineString"},
            }

        ab, bc = drive("A", "B", 3), drive("B", "C", 5)
        _, lines, skipped = chain(
            points, {"features": [drive("A", "X", 2), ab, drive("A", "B", 4), bc]}
        )
        self.assertEqual(lines, [ab, bc])
        self.assertEqual(skipped, [("A", "X", 2), ("A", "B", 4)])
        for bad in [[ab], [ab, ab, bc], [bc, ab]]:
            with self.assertRaises(ValueError):
                chain(points, {"features": bad})

    def test_parallel_different_vertex_density(self):
        a = Curve([np.array([[0, 0], [3, 0], [3, 0], [20, 0]])])
        b = Curve([np.array([[20, 100], [0, 100]])])
        for d in (a.towards(b), b.towards(a)):
            self.assertAlmostEqual(d["mean_m"], 100)
            self.assertEqual(d["within_pct"], {"50": 0, "100": 100, "200": 100})

    def test_unbridged_gap_changes_directional_coverage(self):
        a = Curve([np.array([[0, 0], [50, 0]]), np.array([[350, 0], [400, 0]])])
        b = Curve([np.array([[0, 0], [400, 0]])])
        self.assertEqual(a.length, 100)
        self.assertEqual(a.towards(b)["mean_m"], 0)
        self.assertEqual(b.towards(a)["within_pct"]["50"], 50)
        with self.assertRaises(ValueError):
            Curve([np.array([[1, 1], [1, 1]])])

    def test_centers_overlay_and_outside(self):
        rc = [(0, 0), (1, 2)]
        xy = centers(rc, self.grid)
        self.assertEqual([cell(p, self.grid) for p in xy], rc)
        self.assertEqual(overlay([xy], self.grid), [[[0.5, 1.5], [2.5, 0.5]]])
        with self.assertRaises(ValueError):
            cell((130, 190), self.grid)

    def test_terrain_splits_each_cell_by_length(self):
        angles = np.array([[0, 18, 7], [1, 2, 3]])
        curve = Curve([np.array([[105, 195], [125, 195]])])
        t = terrain(curve, self.grid, angles, self.geo)
        self.assertEqual(t["class_pct"], {"0": 0, "1": 25, "2": 25, "3": 0, "4": 50})
        self.assertEqual(t["raster_p95_deg"], 18)
        with self.assertRaises(ValueError):
            terrain(
                Curve([np.array([[99, 195], [115, 195]])]), self.grid, angles, self.geo
            )

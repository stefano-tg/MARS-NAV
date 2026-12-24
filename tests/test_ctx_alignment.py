"""Synthetic correspondences only. Never infer a measured offset from this fixture."""

import unittest

import numpy as np

from scripts.check_ctx_alignment import measure


class AlignmentTests(unittest.TestCase):
    def setUp(self):
        self.meta = {
            "shape": (50, 50),
            "pixel_size_x_m": 60,
            "pixel_size_y_m": 80,
            "dem_crs": "test",
            "ortho_crs": "test",
            "dem_transform": (),
            "ortho_transform": (),
        }
        self.pairs = np.array([[[i, i], [i + 1, i + 1]] for i in range(10)])

    def test_known_translation(self):
        report = measure(self.pairs, self.meta)
        self.assertAlmostEqual(report["raw_mean_m"], 100)
        self.assertAlmostEqual(report["residual_mean_m"], 0)

    def test_too_few_or_duplicate_points(self):
        with self.assertRaises(ValueError):
            measure(self.pairs[:-1], self.meta)
        self.pairs[-1] = self.pairs[0]
        with self.assertRaises(ValueError):
            measure(self.pairs, self.meta)

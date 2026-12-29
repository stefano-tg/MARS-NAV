"""Analytic, separation and row-level checks for the six-scale experiment."""

import csv
import json
import unittest

import numpy as np

from scripts.hirise_windows import DOCS, ORIGIN, C, H, M, locate, positions
from scripts.terrain_scales import (
    BUFFER,
    STEPS,
    blocked,
    counts,
    crosses,
    losses,
    rebin,
    slopes,
    splits,
)


class TestScales(unittest.TestCase):
    def test_uniform_surface_and_ramp(self):
        lat = 18.45
        xy = np.array([[M * C * 77.41, M * lat]])
        idx = locate([{"lon_e": 77.41, "lat_pc": lat}], "trn")
        y, x = np.mgrid[-H : H + 1, -H : H + 1]
        coslat = np.array([np.cos(np.radians(lat))])
        for s in STEPS:
            for phase in (0, 0.5):
                flat = rebin(np.ones_like(x) * -2140, idx[0], xy[0], s, phase)
                np.testing.assert_allclose(flat, -2140, atol=1e-8, rtol=0)
                # X spacing in the original TRN projection is cos(lat) in ground metres.
                z = -2100 + 0.25 * x * coslat[0] - 0.15 * y
                slope = slopes(z[None], idx, xy, coslat, s, phase)
                # TRN cells are piecewise constant, not a continuous ramp. The
                # integral of (source centre - x) is t(C-t)/2 inside each pixel.
                edge = 4329000 + phase * s
                center_left = edge + s * np.floor((xy[0, 0] - edge) / s)
                edges = center_left + s * np.arange(-1, 3)
                t = (edges - ORIGIN["trn"][0] * C) % C
                primitive = t * (C - t) / 2
                correction = (np.diff(primitive)[2] - np.diff(primitive)[0]) / (
                    2 * s * s
                )
                expected = 0.25 * (1 + correction)
                np.testing.assert_allclose(slope, [[expected, 0.15]], atol=1e-8, rtol=0)
                self.assertLessEqual(
                    abs(slope[0, 0] - 0.25), 0.25 * C * C / (8 * s * s) + 1e-8
                )

    def test_nodata(self):
        z = np.ones((2 * H + 1, 2 * H + 1))
        z[H, H] = np.nan
        idx = locate([{"lon_e": 77.41, "lat_pc": 18.45}], "trn")[0]
        for step in STEPS:
            block = rebin(z, idx, [77.41 * M * C, 18.45 * M], step)
            self.assertTrue(np.isnan(block[1, 1]))

    def test_separation_in_both_partitions(self):
        rows = positions()
        x = np.array([float(r["lon_e"]) * M * C for r in rows])
        sites = np.array([int(r["rmc"].split("_")[0]) for r in rows])
        for offset in (0, 1000):
            appearances = np.zeros(len(x), int)
            for left, train, test in splits(x, sites, offset):
                self.assertFalse(np.any(train & test))
                self.assertFalse(set(sites[test]) & set(sites[train]))
                self.assertGreaterEqual(abs(x[train, None] - x[test]).min(), BUFFER)
                self.assertTrue(((x[test] >= left) & (x[test] < left + 2000)).all())
                appearances += test
            np.testing.assert_array_equal(appearances, 1)

    def test_holdout_outcome_cannot_change_its_choice(self):
        x = np.repeat([1000, 3000, 5000], 4)
        sites = np.arange(len(x))
        obs = np.zeros((len(x), 3))
        obs[:, 2] = np.tile([10, 12, 20, 21], 3)
        pred = np.repeat(obs[:, None, :], 6, axis=1)
        pred[:, 0, 2] = 10
        pred[:, 2:, 2] = 18

        def choose():
            return blocked(pred, obs, x, sites, np.ones(len(x)))[1]

        a = choose()
        obs[:4, 2] = [30, 31, 1, 2]
        b = choose()
        for key in a:
            np.testing.assert_array_equal(a[key][:4], b[key][:4])
            np.testing.assert_array_equal(b[key][:4], 1)

    def test_alert_strict_cut_and_missing(self):
        z = np.array([[0, 15], [15, 15.01], [17, 16], [20, np.nan]])
        np.testing.assert_array_equal(crosses(z), [0, 1, 0, -1])
        a = np.array([15.0, 16.0, 17.0, 18.0])
        b = np.array([15.0, 15.0, 14.0, 16.0])
        self.assertAlmostEqual(counts(a, b)["balanced"], 1 / 3)
        self.assertIsNone(counts(a, np.ones(4))["balanced"])
        with self.assertRaises(ValueError):
            losses(np.ones((4, 6)), np.ones(4))

    def test_results_and_geographic_selection_from_csv(self):
        results = json.loads((DOCS / "terrain_scales.json").read_text(encoding="utf8"))
        with (DOCS / "terrain_scales.csv").open(newline="", encoding="utf8") as src:
            rows = list(csv.DictReader(src))
        paired = [r for r in rows if r["common"] == "1"]
        self.assertEqual((len(rows), len(paired)), (551, 481))
        for r in rows:
            if r["common"] == "0":
                self.assertEqual(r["mae_deg"], "")
                self.assertEqual(r["scale"], "-1")

        def col(key):
            return np.array([float(r[key]) for r in paired])

        ch = col("chassis")
        for step in STEPS:
            h = col(f"h{step}")
            metrics = results["paired"][str(step)]
            self.assertAlmostEqual(
                np.mean(abs(h - ch)), metrics["tilt"]["mae_deg"], delta=1e-6
            )
            self.assertEqual(
                int(sum((ch > 15) & (h <= 15))), metrics["counts"]["chassis_only"]
            )
        self.assertEqual(len(results["blocked"]["folds"]), 7)
        for fold in results["blocked"]["folds"]:
            for name in ("mae", "balanced"):
                fitted = STEPS[np.argmin(fold[name]["training_loss"])]
                self.assertEqual(fitted, fold[name]["step"])
                np.testing.assert_array_equal(
                    col(name + "_m")[col("sector_west_m") == fold["west_m"]], fitted
                )
        disagree = (ch > 15) != (col("mae_deg") > 15)
        self.assertEqual(
            (sum(disagree), sum(col("scale")), sum(disagree & (col("scale") == 1))),
            (27, 58, 22),
        )
        self.assertEqual(col("sol")[np.argmax(abs(col("mae_deg") - ch))], 763)

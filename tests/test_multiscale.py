import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import rasterio
from rasterio.transform import from_origin

from scripts.analyze_multiscale_slope import classes, exposure, native_slope, slope


class TestScale(unittest.TestCase):
    def test_thresholds(self):
        s = np.array([np.nan, 0.0, 5.0, 5.01, 10.0, 10.01, 15.0, 15.01])
        np.testing.assert_array_equal(classes(s), [0, 1, 1, 2, 2, 3, 3, 4])

    def test_fixed_line_and_nodata(self):
        t = from_origin(0, 200, 100, 100)
        path = [(50, 150), (150, 50)]
        s = np.array([[8.0, 20.0], [20.0, np.nan]])
        result = exposure(path, s, t)
        self.assertEqual(result["class_pct"]["unknown"], 50)
        self.assertEqual(result["class_pct"]["moderate"], 50)
        self.assertEqual(result, exposure(path[::-1], s, t))

    def test_native_ramp(self):
        t = from_origin(0, 300, 20, 20)
        dem = np.tile(np.arange(15, dtype="float32") * 2, (15, 1))
        expected = np.tile([4.0, 14.0, 24.0], (3, 1))
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "test.tif"
            with rasterio.open(
                file,
                "w",
                driver="GTiff",
                width=15,
                height=15,
                count=1,
                dtype="float32",
                transform=t,
                crs="+proj=eqc +R=3396190 +units=m",
            ) as dst:
                dst.write(dem, 1)
                grid = SimpleNamespace(bounds=dst.bounds, crs=dst.crs, shape=(3, 3))
            native, _ = native_slope(file, grid, expected)
            np.testing.assert_allclose(native, np.degrees(np.arctan(0.1)), rtol=1e-6)
            raw = slope(expected, from_origin(0, 300, 100, 100))
            self.assertAlmostEqual(float(raw[1, 1]), float(native[1, 1]), places=5)
            with self.assertRaises(AssertionError):
                native_slope(file, grid, expected + 5)

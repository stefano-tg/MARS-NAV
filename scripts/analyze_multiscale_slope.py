"""Compare slopes on the V9 footprint and along a fixed projected polyline."""

import argparse
import itertools
import json
from hashlib import sha256
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from scipy.ndimage import gaussian_filter

from backend.app.routing.engine import calculate_route
from backend.app.v9_api import DEM, RISK, ROOT
from scripts.experiment_c1 import CASES, HASHES

NATIVE = ROOT / "data/raw/jezero_ctx/M20_JezeroCrater_CTXDEM_20m.tif"


def slope(z, t, smooth=False):
    valid = np.isfinite(z)
    if smooth:
        den = gaussian_filter(valid.astype("float32"), 1.0)
        z = np.divide(
            gaussian_filter(np.where(valid, z, 0), 1.0),
            den,
            out=np.full_like(z, np.nan),
            where=den > 0.5,
        )
    gy, gx = np.gradient(z, abs(t.e), abs(t.a))
    return np.where(valid, np.degrees(np.arctan(np.hypot(gx, gy))), np.nan)


def classes(s):
    return np.where(np.isfinite(s), 1 + np.searchsorted([5.0, 10.0, 15.0], s), 0)


def distribution(s):
    vals = s[np.isfinite(s)]
    if not vals.size:
        raise ValueError("No finite slopes")
    return {
        "cells": int(vals.size),
        "percentiles_deg": dict(
            zip(
                ("p50", "p90", "p95", "p99"),
                np.percentile(vals, [50, 90, 95, 99]).tolist(),
            )
        ),
        "max_deg": float(vals.max()),
        "above_15_pct": 100 * float(np.mean(vals > 15)),
    }


def split_segment(a, b, t):
    """Split by every crossed pixel edge, using the same projected line at all scales."""
    x, y = ~t * a
    u, v = ~t * b
    cuts = {0.0, 1.0}
    for start, end in ((x, u), (y, v)):
        if start != end:
            for boundary in range(
                int(np.floor(min(start, end))) + 1, int(np.ceil(max(start, end)))
            ):
                cuts.add((boundary - start) / (end - start))
    length = float(np.hypot(b[0] - a[0], b[1] - a[1]))
    # Coalesce near-identical x/y intersections at exact grid corners.
    cuts = sorted({round(f, 10) for f in cuts})
    for lo, hi in itertools.pairwise(cuts):
        mid = (lo + hi) / 2
        yield (
            (int(np.floor(y + mid * (v - y))), int(np.floor(x + mid * (u - x)))),
            length * (hi - lo),
        )


def exposure(xy, s, t):
    codes = classes(s)
    lengths = np.zeros(5)
    for a, b in itertools.pairwise(xy):
        for cell, length in split_segment(a, b, t):
            lengths[codes[cell]] += length
    if not lengths.sum():
        raise ValueError("Zero length")
    return {
        "distance_m": float(lengths.sum()),
        "class_pct": dict(
            zip(
                ("unknown", "low", "moderate", "high", "restricted"),
                (100 * lengths / lengths.sum()).tolist(),
            )
        ),
    }


def native_slope(file, grid, expected):
    with rasterio.open(file) as src:
        if (
            src.crs != grid.crs
            or src.transform.b
            or src.transform.d
            or src.transform.a <= 0
            or src.transform.e >= 0
            or not np.allclose(src.res, (20, 20), rtol=0, atol=1e-4)
            or not np.allclose(src.bounds, grid.bounds, rtol=0, atol=0.001)
        ):
            raise ValueError("Incompatible 20 m CRS, resolution or footprint")
        avg = src.read(
            1, out_shape=grid.shape, masked=True, resampling=Resampling.average
        ).filled(np.nan)
        cov = (
            src.read_masks(1, out_shape=grid.shape, resampling=Resampling.average)
            / 255.0
        )
        avg[(cov < 0.95) | (avg <= -100000)] = np.nan
        np.testing.assert_allclose(avg, expected, rtol=0, atol=0.001, equal_nan=True)
        z = src.read(1, masked=True).astype("float32").filled(np.nan)
        z[z <= -100000] = np.nan
        return slope(z, src.transform), src.transform


def run(native=NATIVE):
    for key, file in [("dem", DEM), ("risk", RISK)]:
        if sha256(file.read_bytes()).hexdigest() != HASHES[key]:
            raise ValueError("V9 raster changed")
    with rasterio.open(DEM) as ds, rasterio.open(RISK) as rs:
        z = ds.read(1, masked=True).filled(np.nan)
        risk = rs.read(1)
        t = ds.transform
        grids = {"100m_raw": (slope(z, t), t), "100m_sigma1": (slope(z, t, True), t)}
        np.testing.assert_array_equal(classes(grids["100m_sigma1"][0]), risk)
        if native.exists():
            grids["20m"] = native_slope(native, ds, z)
        base = calculate_route(risk, z, *CASES["reference"], *ds.res, "equilibrada")
        xy = [ds.xy(r, c) for r, c in base.path]
        report = {
            "source_v9": HASHES,
            "reference": "V9 equilibrada (371,563) to (340,594)",
            "native_sha256": sha256(native.read_bytes()).hexdigest()
            if native.exists()
            else None,
            "grids": {},
        }
        for name, (s, tr) in grids.items():
            report["grids"][name] = {
                "region": distribution(s),
                "fixed_path": exposure(xy, s, tr),
            }
        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--native", type=Path, help="Require this exact 20 m source file"
    )
    args = parser.parse_args()
    if args.native and not args.native.is_file():
        parser.error("Missing native DEM")
    print(json.dumps(run(args.native or NATIVE), indent=2, allow_nan=False))

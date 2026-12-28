"""Extract pinned windows around localized positions without warping the DEMs."""

import argparse
import csv
import hashlib
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import Window

from scripts.ctx_direction import DOCS, INPUTS

M = 3396190 * np.pi / 180
C = np.cos(np.deg2rad(18.4663))
H = 45
HASHES = {
    "waypoints.csv": INPUTS["waypoints.csv"],
    "attitude.csv": "12f9ad78be0c6ce1af36cf09643e11da8bb49af7c361f1a88e972b624c60d804",
    "trn": "44c3819caa33922b06f7a8228534d1e32ab4087aca85144136d825c371c747d8",
    "places": "cfef8ab0e1ea9fe535ba043f3bb2d8fb6389a7c3e8fb265aeef2487f7306587b",
}
# Upper left corner in each product's own equirectangular projection.
ORIGIN = {"trn": (4577366, 1106618), "places": (4340890, 1097070)}


def check_file(path, key):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != HASHES[key]:
            raise ValueError(f"Wrong source for {key}")


def positions():
    tables = []
    for key in ("waypoints.csv", "attitude.csv"):
        path = DOCS / key
        check_file(path, key)
        with path.open(encoding="utf-8", newline="") as f:
            tables.append(list(csv.DictReader(f)))
    result = []
    for w, a in zip(*tables, strict=True):
        if (w["sol"], w["rmc"]) != (a["sol"], a["rmc"]):
            raise ValueError("RMC mismatch")
        if a["status"] == "paired":
            result.append({**w, **a})
    return result


def locate(rows, key):
    x0, y0 = ORIGIN[key]
    xscale = 1 if key == "trn" else C
    x = np.array([float(r["lon_e"]) for r in rows]) * M * xscale
    y = np.array([float(r["lat_pc"]) for r in rows]) * M
    return np.floor(np.column_stack((y0 - y, x - x0))).astype(int)


def extract(src, key, rows):
    check_file(src, key)
    radius = H if key == "trn" else 1
    size = 2 * radius + 1
    patches = []
    with rasterio.open(src) as ds:
        t = ds.transform
        np.testing.assert_allclose(
            (t.a, t.b, t.d, t.e, t.c, t.f),
            (1, 0, 0, -1, *ORIGIN[key]),
            rtol=0,
            atol=1e-6,
        )
        proj = ds.crs.to_dict()
        if (
            proj["proj"] != "eqc"
            or proj["lat_ts"] != (0 if key == "trn" else 18.4663)
            or proj["R"] != 3396190
        ):
            raise ValueError("Unexpected Mars CRS")
        for row, col in locate(rows, key):
            w = Window(int(col - radius), int(row - radius), size, size)
            block = ds.read(1, window=w, boundless=True, masked=True).filled(np.nan)
            block[block < -1e5] = np.nan
            patches.append(block)
    return np.array(patches, dtype="<f4")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("trn", "places", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    rows = positions()
    arrays = {key: extract(getattr(args, key), key, rows) for key in ORIGIN}
    np.savez_compressed(args.output, **arrays)
    for key, a in arrays.items():
        print(key, a.shape, hashlib.sha256(a.tobytes()).hexdigest())

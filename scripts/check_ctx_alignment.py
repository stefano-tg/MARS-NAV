"""Relative landmark QC of the *displayed CTX preview* against V9. No automatic shift."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

import numpy as np
from matplotlib.colors import LightSource
from PIL import Image

from backend.app.v9_api import DEM, MAPS, data
from scripts.experiment_c1 import HASHES
from scripts.validate_alignment_zoom import compute_report, select_landmarks


def load():
    preview = MAPS / "jezero_ctx_ortho_v9.png"
    if (
        sha256(preview.read_bytes()).hexdigest()
        != "0d48f63a74287a227f827b4459b16ec90afb23b6012f3eb1c2ce204b1bacb10f"
        or sha256(DEM.read_bytes()).hexdigest() != HASHES["dem"]
    ):
        raise ValueError("Requires original V9 display preview and DEM")
    d = data()
    shape = d["dem"].shape
    with Image.open(preview) as im:
        rgba = np.asarray(im.resize(shape[::-1], Image.Resampling.BILINEAR))
    display = np.where(rgba[:, :, 3] > 0, rgba[:, :, 0].astype(float), np.nan)
    hill = LightSource(azdeg=315, altdeg=45).hillshade(
        d["dem"], dx=d["xres"], dy=d["yres"]
    )
    return (
        hill,
        display,
        {
            "shape": shape,
            "pixel_size_x_m": d["xres"],
            "pixel_size_y_m": d["yres"],
            "dem_crs": d["crs"].to_wkt(),
            "dem_transform": d["transform"].to_gdal(),
            "ortho_crs": "PNG has no embedded CRS. V9 display extent assumed.",
            "ortho_transform": d["transform"].to_gdal(),
        },
    )


def measure(points, meta):
    if points.shape[1:] != (2, 2) or len(points) < 10 or not np.isfinite(points).all():
        raise ValueError("Select at least ten complete pairs")
    for group in (points[:, 0], points[:, 1]):
        if (
            len(np.unique(group, axis=0)) < len(group)
            or np.any(group < -0.5)
            or np.any(group >= np.array(meta["shape"][::-1]) - 0.5)
        ):
            raise ValueError("Duplicate or out-of-bounds landmark")
    report, delta, residual = compute_report(points, meta)
    scale = [meta["pixel_size_x_m"], meta["pixel_size_y_m"]]
    report.update(
        raw_mean_m=float(np.linalg.norm(delta * scale, axis=1).mean()),
        residual_mean_m=float(np.linalg.norm(residual * scale, axis=1).mean()),
        pairs_col_row=points.tolist(),
        extent_assumption="V9 screen overlay, not a geodetic registration. Positive dy points down.",
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    hill, preview, meta = load()
    pairs = select_landmarks(hill, preview, label="CTX V9", minimum=10)
    report = measure(pairs, meta)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(report, out, indent=2, allow_nan=False, ensure_ascii=False)

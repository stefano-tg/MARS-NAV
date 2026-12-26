"""Audit three CTX slope grids, keeping fixed traces separate from A* replanning."""

import argparse
import csv
import json
from hashlib import sha256
from itertools import pairwise
from pathlib import Path

import numpy as np
import pyproj
import rasterio
from scipy.sparse import csr_matrix

from backend.app.routing.engine import calculate_route
from backend.app.routing.science import VEHICLES
from backend.app.v9_api import DEM, RISK, data
from scripts.analyze_multiscale_slope import (
    classes,
    distribution,
    native_slope,
    slope,
    split_segment,
)
from scripts.compare_perseverance import CASES, SOURCES, Curve, cell, centers, chain
from scripts.experiment_c1 import CASES as BASE
from scripts.experiment_c1 import HASHES

CTX_URL = "https://asc-pds-services.s3.us-west-2.amazonaws.com/mosaic/mars2020_trn/CTX/ScienceInvestigationMaps_JPL/M20_JezeroCrater_CTXDEM_20m.tif"
CTX_HASH = "ba7f706ea1b5d63a562f28a7dcf7a7f3c79bce7f048e6974b57e8a33c30d1ba2"
V9, RAW, NATIVE = "100m_sigma1", "100m_raw", "20m"
PROFILE = "equilibrada"


def verify(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Unexpected input snapshot: {path.name}")


def grids(native):
    for file, digest in [
        (native, CTX_HASH),
        (DEM, HASHES["dem"]),
        (RISK, HASHES["risk"]),
    ]:
        verify(file, digest)
    base = data()
    dem, t = base["dem"], base["transform"]
    with rasterio.open(DEM) as ds:
        angles, tr = native_slope(native, ds, dem)
    with rasterio.open(native) as src:
        z = src.read(1, masked=True).astype("float32").filled(np.nan)
        z[z <= -100000] = np.nan
    out = {}
    for name, arr, angle, transform in (
        (V9, dem, slope(dem, t, True), t),
        (RAW, dem, slope(dem, t), t),
        (NATIVE, z, angles, tr),
    ):
        out[name] = {
            "dem": arr,
            "angle": angle,
            "risk": classes(angle).astype("uint8"),
            "rows": arr.shape[0],
            "cols": arr.shape[1],
            "transform": transform,
        }
    np.testing.assert_array_equal(out[V9]["risk"], base["risk"])
    return out


def overlaps(count, fine):
    """Fractional overlap in fine-pixel units, for equal footprints."""
    breaks = np.unique(np.r_[np.arange(fine + 1), np.linspace(0, fine, count + 1)])
    mid = (breaks[:-1] + breaks[1:]) / 2
    return csr_matrix(
        (np.diff(breaks), ((mid * count / fine).astype(int), mid.astype(int))),
        shape=(count, fine),
    )


def common_areas(coarse, fine):
    # Only the native derivative has holes in this snapshot. Fail on changed support.
    if not np.isfinite(coarse).all():
        raise ValueError("Missing coarse slopes require a new common mask")
    h, w = coarse.shape
    y, x = overlaps(h, fine.shape[0]), overlaps(w, fine.shape[1])
    valid = np.isfinite(fine)
    weights = (x @ (y @ valid).T).T
    np.testing.assert_allclose(weights.sum(), valid.sum(), rtol=1e-10)
    return weights


def describe(angle, weight=None):
    """Inverse empirical CDF and degree bins [0,1], (1,2], ... on shared support."""
    q = np.array([0.50, 0.90, 0.95, 0.99])
    if weight is None:
        a = angle[np.isfinite(angle)]
        values = np.quantile(a, q, method="inverted_cdf")
        above = float(100 * (a > 15).mean())
        bins = np.bincount(np.maximum(np.ceil(a).astype(int) - 1, 0), minlength=90)
    else:
        keep = weight > 0
        a = angle[keep]
        w = weight[keep]
        idx = np.argsort(a)
        cum = np.cumsum(w[idx])
        values = a[idx[np.searchsorted(cum, q * cum[-1])]]
        above = float(100 * w[a > 15].sum() / w.sum())
        bins = np.bincount(
            np.maximum(np.ceil(a).astype(int) - 1, 0), weights=w, minlength=90
        )
    return {
        "above_15_pct": above,
        "max_deg": float(a.max()),
        **dict(
            zip(
                ("p50_deg", "p90_deg", "p95_deg", "p99_deg"),
                values.tolist(),
                strict=True,
            )
        ),
        "histogram_pct": (100 * bins / bins.sum()).tolist(),
    }


def trace_stats(parts, g):
    # Do not join discontinuous drives. Retain missing lengths in the denominator.
    s = g["angle"]
    values, meters = [], []
    for part in parts:
        for a, b in pairwise(part):
            for (r, c), length in split_segment(tuple(a), tuple(b), g["transform"]):
                if not (0 <= r < s.shape[0] and 0 <= c < s.shape[1]):
                    raise ValueError("Trace outside CTX")
                if length > 0:
                    values.append(s[r, c])
                    meters.append(length)
    angles, m = np.array(values), np.array(meters)
    if not len(m):
        raise ValueError("Empty trace")
    length = float(m.sum())
    good = np.isfinite(angles)
    codes = classes(angles)
    totals = np.bincount(codes, weights=m, minlength=5)
    result = {
        "length_m": length,
        "class_pct": [float(100 * v / length) for v in totals],
        "unknown_m": float(totals[0]),
        "restricted_m": float(totals[4]),
        "p95_deg": None,
        "max_deg": None,
    }
    if good.any():
        order = np.argsort(angles[good])
        cum = np.cumsum(m[good][order])
        result["p95_deg"] = float(
            angles[good][order[np.searchsorted(cum, 0.95 * cum[-1])]]
        )
        result["max_deg"] = float(angles[good].max())
    return result


def fixed(parts, levels):
    stats = {name: trace_stats(parts, g) for name, g in levels.items()}
    distances = [row["length_m"] for row in stats.values()]
    np.testing.assert_allclose(distances, distances[0], rtol=1e-9)
    return stats


def mission(folder):
    files = ["M20_waypoints.json", "M20_traverse.json"]
    for f in files:
        verify(folder / f, SOURCES[f][1])
    w, lines, _ = chain(*(json.loads((folder / f).read_bytes()) for f in files))
    proj = pyproj.Proj(data()["crs"].to_wkt())
    xy = np.array(proj([p["lon"] for p in w], [p["lat"] for p in w])).T
    check = np.array([(p["easting"], p["northing"]) for p in w])
    np.testing.assert_allclose(xy, check, rtol=0, atol=0.01)
    parts = []
    for line in lines:
        coords = np.array(line["geometry"]["coordinates"])
        parts.append(np.array(proj(*coords[:, :2].T)).T)
    return w, xy, parts


def transitions(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if a.shape != b.shape or not (np.isfinite(a).all() and np.isfinite(b).all()):
        raise ValueError("Need paired finite observations")
    a, b = a > 15, b > 15
    return {
        "remain_restricted": int((a & b).sum()),
        "leave": int((a & ~b).sum()),
        "enter": int((~a & b).sum()),
        "neither": int((~a & ~b).sum()),
    }


def sample_points(w, xy, levels):
    rows = []
    for p, pos in zip(w, xy, strict=True):
        row = {"sol": p["sol"], "rmc": p["RMC"], "lon_e": p["lon"], "lat_pc": p["lat"]}
        for name, g in levels.items():
            r, c = cell(pos, g)
            row[name + "_deg"] = float(g["angle"][r, c])
            if name == V9:
                row.update(row100=r, col100=c)
            if name == NATIVE:
                row.update(row20=r, col20=c)
                window = g["risk"][max(0, r - 1) : r + 2, max(0, c - 1) : c + 2]
                row.update(
                    valid9=int((window > 0).sum()), restricted9=int((window == 4).sum())
                )
        rows.append(row)
    vals = {k: np.array([r[k + "_deg"] for r in rows]) for k in levels}
    blocked = [r for r in rows if r[V9 + "_deg"] > 15]
    counts = {
        "final": len(rows),
        "v9_restricted_distinct_cells": len(
            {(a["row100"], a["col100"]) for a in blocked}
        ),
        "native_restricted_distinct_cells": len(
            {(a["row20"], a["col20"]) for a in rows if a[NATIVE + "_deg"] > 15}
        ),
        "restricted": {k: int((v > 15).sum()) for k, v in vals.items()},
        "v9_restricted_mixed_native_window": sum(
            0 < r["restricted9"] < r["valid9"] for r in blocked
        ),
        "v9_restricted_incomplete_window": sum(r["valid9"] != 9 for r in blocked),
        "comparisons": {
            a + "_to_" + b: transitions(vals[a], vals[b])
            for a, b in ((V9, RAW), (V9, NATIVE), (RAW, NATIVE))
        },
    }
    return rows, counts


def replan(endpoints, levels, actual=None):
    results = {}
    for name, g in levels.items():
        anchor = [cell(p, g) for p in endpoints]
        t = g["transform"]
        r = results[name] = {
            "cells": anchor,
            "snap_m": np.linalg.norm(centers(anchor, g) - endpoints, axis=1).tolist(),
            "endpoint_classes": [int(g["risk"][rc]) for rc in anchor],
        }
        if any(x not in (1, 2, 3) for x in r["endpoint_classes"]):
            r["status"] = "blocked_endpoint"
            continue
        try:
            route = calculate_route(
                g["risk"],
                g["dem"],
                *anchor,
                t.a,
                -t.e,
                PROFILE,
                cost_model="scientific",
                max_abs_grade=VEHICLES["science"].grade_limit,
            )
        except RuntimeError as error:
            if not str(error).startswith("No existe una ruta transitable"):
                raise
            r["status"] = "no_path"
            continue
        if len(route.path) < 2:
            r.update(status="same_cell", length_m=0.0, path=route.path)
            continue
        path = centers(route.path, g)
        r.update(
            status="ok",
            length_m=route.distance_m,
            ascent_m=route.ascent_m,
            path=route.path,
            exposure=fixed([path], levels),
        )
        if actual is not None:
            curve = Curve([path])
            forward, reverse = actual.towards(curve), curve.towards(actual)
            r.update(
                jpl_within_100_pct=forward["within_pct"]["100"],
                symmetric_mean_m=(forward["mean_m"] + reverse["mean_m"]) / 2,
            )
    return results


def run(native, folder):
    levels = grids(native)
    w, xy, parts = mission(folder)
    rows, summary = sample_points(w, xy, levels)
    out = {
        "native_url": CTX_URL,
        "native_sha256": CTX_HASH,
        "v9": HASHES,
        "jpl": {k: v for k, v in SOURCES.items() if k.endswith(".json")},
        "model": {
            "profile": PROFILE,
            "cost": "scientific",
            "max_step_deg": VEHICLES["science"].max_angle_deg,
            "aeb": False,
        },
        "points": summary,
        "region": {},
        "fixed": {},
        "replanned": {},
    }
    fine = levels[NATIVE]["angle"]
    weight = common_areas(levels[V9]["angle"], fine)
    out["common_km2"] = float(weight.sum() * 20**2 / 1e6)
    for k, g in levels.items():
        s = g["angle"]
        common_stats = describe(s, None if k == NATIVE else weight)
        out["region"][k] = {
            "shape": s.shape,
            "missing_slopes": int(np.isnan(s).sum()),
            "all_valid": distribution(s),
            "common_area": common_stats,
        }
    g = levels[V9]
    t = g["transform"]
    original = calculate_route(
        g["risk"], g["dem"], *BASE["reference"], t.a, -t.e, PROFILE
    )
    ref = centers(original.path, g)
    out["fixed"]["reference"] = fixed([ref], levels)
    out["replanned"]["reference"] = replan(ref[[0, -1]], levels)
    idx = {p["RMC"]: i for i, p in enumerate(w)}
    for name, (a, b) in CASES.items():
        i, j = idx[a], idx[b]
        drives = parts[i:j]
        out["fixed"][name] = fixed(drives, levels)
        out["replanned"][name] = replan(xy[[i, j]], levels, Curve(drives))
    return out, rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("native", "nasa", "output"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    report, rows = run(args.native, args.nasa)
    args.output.mkdir(exist_ok=True, parents=True)
    (args.output / "scale.json").write_text(
        json.dumps(report, separators=(",", ":"), allow_nan=False) + "\n",
        encoding="utf-8",
    )
    with (args.output / "waypoints.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

"""Reproduce the CTX contrast with NASA/JPL map lines and PDS PLACES controls.

Run from the project root. Downloads are explicit and pinned to audited bytes.
No interpolation over breaks, map matching or automatic endpoint relocation.
"""

import argparse
import csv
import json
from hashlib import sha256
from itertools import pairwise
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import pyproj
import shapely as sh

from backend.app.routing.engine import PROFILES, calculate_route
from backend.app.routing.science import VEHICLES, geology
from backend.app.v9_api import data
from scripts.analyze_multiscale_slope import slope, split_segment
from scripts.experiment_c1 import HASHES, read_grid

MMGIS = "https://mars.nasa.gov/mmgis-maps/M20/Layers/json/"
PDS = "https://pds-geosciences.wustl.edu/m2020/urn-nasa-pds-mars2020_rover_places/data_localizations/"
SOURCES = {
    "M20_traverse.json": (
        MMGIS + "M20_traverse.json",
        "529fd1cc12542ca019877ed98f8b8b616fcf5e32071feab5e292ac5ef1453387",
    ),
    "M20_waypoints.json": (
        MMGIS + "M20_waypoints.json",
        "81773ca36b97779769ddd2b74b7d9e7449810a14c044b9504f24789075d3a15d",
    ),
    "best_interp.csv": (
        PDS + "best_interp.csv",
        "56553bbcf7e3a8aadaa07d7cff7fa574103380f0bd130841ef9bfa7d1e5d2d2e",
    ),
}
BANDS = (50, 100, 200)
STEP = 5.0
CASES = {
    "mission": ("3_0", "94_0"),
    "hawksbill": ("26_2142", "26_4200"),
    "single_drive": ("26_2548", "26_3008"),
}


def inputs(folder, download):
    for name, (url, digest) in SOURCES.items():
        path = folder / name
        if not path.is_file() and download:
            folder.mkdir(parents=True, exist_ok=True)
            with urlopen(url, timeout=90) as src:
                raw = src.read()
            if sha256(raw).hexdigest() != digest:
                raise ValueError(
                    f"{name} has changed. Review the new release before changing checksums."
                )
            with path.open("xb") as out:
                out.write(raw)
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unrecognized snapshot: {name}")


def chain(waypoints, traverse):
    """One matching LineString per consecutive final waypoint pair, in file order."""
    w = [
        f["properties"]
        for f in waypoints["features"]
        if f["properties"]["final"] == "y"
    ]
    if len({p["RMC"] for p in w}) != len(w):
        raise ValueError("Repeated final RMC")
    expected = {(a["RMC"], b["RMC"], b["sol"]) for a, b in pairwise(w)}
    lines, skipped = [], []
    for f in traverse["features"]:
        p = f["properties"]
        key = (p["fromRMC"], p["toRMC"], p["sol"])
        if key not in expected:
            skipped.append(key)
            continue
        if f["geometry"]["type"] != "LineString":
            raise ValueError("Expected LineString")
        lines.append(f)
    if len(lines) != len(w) - 1 or any(
        (f["properties"]["fromRMC"], f["properties"]["toRMC"], f["properties"]["sol"])
        != (a["RMC"], b["RMC"], b["sol"])
        for (a, b), f in zip(pairwise(w), lines, strict=True)
    ):
        raise ValueError("Incomplete, duplicated or reordered final drive chain")
    return w, lines, skipped


def edges(parts):
    a = np.vstack([p[:-1] for p in parts])
    b = np.vstack([p[1:] for p in parts])
    lengths = np.linalg.norm(b - a, axis=1)
    keep = lengths > 0
    if not keep.any():
        raise ValueError("No positive length")
    return a[keep], b[keep], lengths[keep]


class Curve:
    def __init__(self, parts):
        self.parts = parts
        a, b, lengths = edges(parts)
        self.length = float(lengths.sum())
        self.tree = sh.STRtree(sh.linestrings(np.stack((a, b), axis=1)))
        n = np.ceil(lengths / STEP).astype(int)
        ids = np.repeat(np.arange(len(n)), n)
        offsets = np.arange(len(ids)) - np.repeat(np.cumsum(n) - n, n)
        u = (offsets + 0.5) / n[ids]
        self.samples = sh.points(a[ids] + u[:, None] * (b - a)[ids])
        self.weights = lengths[ids] / n[ids]

    def towards(self, other):
        # Point-to-segment distances. Never draw straight chords across JPL gaps.
        indices, dist = other.tree.query_nearest(
            self.samples, return_distance=True, all_matches=False
        )
        order = np.argsort(indices[0])
        np.testing.assert_array_equal(indices[0, order], np.arange(len(self.samples)))
        dist = dist[order]
        return {
            "mean_m": float(np.average(dist, weights=self.weights)),
            "max_sampled_m": float(dist.max()),
            "within_pct": {
                str(r): min(
                    100.0, float(100 * self.weights[dist <= r].sum() / self.length)
                )
                for r in BANDS
            },
        }


def terrain(curve, grid, angles, geo):
    lengths = np.zeros_like(angles, dtype=float)
    for part in curve.parts:
        for a, b in pairwise(part):
            for (row, col), metres in split_segment(a, b, grid["transform"]):
                if not (0 <= row < lengths.shape[0] and 0 <= col < lengths.shape[1]):
                    raise ValueError("Track outside grid")
                lengths[row, col] += metres
    np.testing.assert_allclose(lengths.sum(), curve.length, rtol=1e-9)
    visited = lengths > 0
    m = lengths[visited]
    classes = grid["risk"][visited]
    s = angles[visited]
    if not np.isfinite(s).all():
        raise ValueError("Invalid slope on path")
    order = np.argsort(s)
    p95 = s[order[np.searchsorted(np.cumsum(m[order]), 0.95 * curve.length)]]

    def pct(mask):
        return min(100.0, float(100 * m[mask].sum() / curve.length))

    uid = geo.ids[visited]
    return {
        "projected_m": curve.length,
        "class_pct": {str(k): pct(classes == k) for k in range(5)},
        "raster_p95_deg": float(p95),
        "raster_max_deg": float(s.max()),
        "units": sorted(geo.labels[i] for i in np.unique(uid) if i),
        "center_mapped_pct": pct(uid > 0),
        "aeb_touched_pct": pct(geo.aeb[visited]),
    }


def cell(xy, grid):
    col, row = (~grid["transform"]) * tuple(xy)
    if not (0 <= row < grid["rows"] and 0 <= col < grid["cols"]):
        raise ValueError("Waypoint outside grid")
    return int(row), int(col)


def centers(path, grid):
    return np.asarray([grid["transform"] * (c + 0.5, r + 0.5) for r, c in path])


def overlay(parts, grid):
    # For display only. Simplify individual drives in projected metres.
    # Preserve all gaps and fractional pixel coordinates.
    t = grid["transform"]
    lines = []
    for part in parts:
        if not np.any(np.diff(part, axis=0)):
            continue
        xy = np.asarray(sh.LineString(part).simplify(2.5).coords)
        pixel = np.column_stack(
            ((xy[:, 0] - t.c) / t.a, grid["rows"] - (xy[:, 1] - t.f) / t.e)
        )
        lines.append(np.round(pixel, 4).tolist())
    return lines


def run(folder):
    for key in HASHES:
        read_grid(key)
    grid = data()
    geo = geology()
    angles = slope(grid["dem"], grid["transform"], True)
    proj = pyproj.Proj(grid["crs"].to_wkt())
    waypoints, traverse = [
        json.loads((folder / name).read_bytes())
        for name in ("M20_waypoints.json", "M20_traverse.json")
    ]
    w, lines, skipped = chain(waypoints, traverse)
    # The map file advertises an Earth EPSG code. Use its numerical east
    # longitude and planetocentric latitude directly on the CTX Mars sphere.
    xy = np.asarray(proj([a["lon"] for a in w], [a["lat"] for a in w])).T
    check = np.array([[a["easting"], a["northing"]] for a in w])
    maxerr = float(np.linalg.norm(xy - check, axis=1).max())
    if not np.isfinite(maxerr) or maxerr > 0.01:
        raise ValueError("JPL projected-coordinate check failed")
    with (folder / "best_interp.csv").open(encoding="utf-8", newline="") as inp:
        pds = {
            a["site"] + "_" + a["drive"]: (float(a["easting"]), float(a["northing"]))
            for a in csv.DictReader(inp)
            if a["frame"] == "ROVER"
        }
    errors = [
        np.linalg.norm(pos - pds[a["RMC"]])
        for a, pos in zip(w, check, strict=True)
        if a["RMC"] in pds
    ]
    parts = []
    for f in lines:
        coords = np.asarray(f["geometry"]["coordinates"])
        part = np.asarray(proj(coords[:, 0], coords[:, 1])).T
        if not np.isfinite(part).all():
            raise ValueError("Invalid MMGIS line")
        parts.append(part)
    gaps = [float(np.linalg.norm(a[-1] - b[0])) for a, b in pairwise(parts)]
    deltas = [
        (b["sol"], b["dist_total_m"] - a["dist_total_m"], f["properties"]["length"])
        for (a, b), f in zip(pairwise(w), lines, strict=True)
    ]
    cells = [cell(point, grid) for point in xy]
    quarters = [
        int(np.argmin([abs(a["dist_total_m"] - q * w[-1]["dist_total_m"]) for a in w]))
        for q in (0.25, 0.5, 0.75)
    ]
    audit = {
        "layers": [waypoints["name"], traverse["name"]],
        "raw_features": len(traverse["features"]),
        "final_waypoints": len(w),
        "matched_drives": len(lines),
        "excluded_from_to_sol": skipped,
        "max_waypoint_reprojection_m": maxerr,
        "pds_matching_rover_rmc": len(errors),
        "pds_max_difference_m": float(max(errors)),
        "sum_unbridged_gaps_m": sum(gaps),
        "max_gap_m": max(gaps),
        "sum_length_field_m": sum(x[2] for x in deltas),
        "cumulative_increment_vs_length_over_0.1m": [
            a for a in deltas if abs(a[1] - a[2]) > 0.1
        ],
        "final_waypoints_in_class4": sum(int(grid["risk"][c] == 4) for c in cells),
    }
    audit["quartile_controls"] = [
        {
            "sol": w[i]["sol"],
            "rmc": w[i]["RMC"],
            "cell": cells[i],
            "class": int(grid["risk"][cells[i]]),
        }
        for i in quarters
    ]
    audit["quartile_plan"] = (
        "blocked"
        if any(grid["risk"][cells[i]] not in (1, 2, 3) for i in quarters)
        else "not_run"
    )
    results = {
        "audit": audit,
        "sources": SOURCES,
        "grid_sha256": HASHES,
        "spacing_max_m": STEP,
        "cases": {},
    }
    display = {}
    index = {a["RMC"]: i for i, a in enumerate(w)}
    for name, (ra, rb) in CASES.items():
        ia, ib = index[ra], index[rb]
        ref = Curve(parts[ia:ib])
        anchor = [cells[ia], cells[ib]]
        endpos = centers(anchor, grid)
        report = {
            "rmc": [ra, rb],
            "sol": [w[ia]["sol"], w[ib]["sol"]],
            "cells": anchor,
            "endpoint_offsets_m": np.linalg.norm(
                endpos - xy[[ia, ib]], axis=1
            ).tolist(),
            "cumulative_difference_m": w[ib]["dist_total_m"] - w[ia]["dist_total_m"],
            "drives": ib - ia,
            "jpl": terrain(ref, grid, angles, geo),
            "routes": {},
        }
        if name != "single_drive":
            display[name] = {
                "sol": report["sol"],
                "cells": anchor,
                "lines": overlay(ref.parts, grid),
                "length_m": round(ref.length, 2),
            }
        if name != "mission":
            report["waypoint_chords"] = terrain(
                Curve([xy[ia : ib + 1]]), grid, angles, geo
            )
        for mode in ("v9", "science", "science_aeb"):
            for profile in PROFILES:
                kwargs = (
                    {}
                    if mode == "v9"
                    else {
                        "cost_model": "scientific",
                        "max_abs_grade": VEHICLES["science"].grade_limit,
                        "aeb_mask": geo.aeb if mode == "science_aeb" else None,
                    }
                )
                r = calculate_route(
                    grid["risk"],
                    grid["dem"],
                    *anchor,
                    grid["xres"],
                    grid["yres"],
                    profile,
                    **kwargs,
                )
                plan = Curve([centers(r.path, grid)])
                fwd, rev = ref.towards(plan), plan.towards(ref)
                report["routes"][mode + "/" + profile] = {
                    **terrain(plan, grid, angles, geo),
                    "path": r.path,
                    "jpl_to_plan": fwd,
                    "plan_to_jpl": rev,
                    "symmetric_mean_m": (fwd["mean_m"] + rev["mean_m"]) / 2,
                    "sampled_hausdorff_m": max(
                        fwd["max_sampled_m"], rev["max_sampled_m"]
                    ),
                }
        if name in display:
            # Archived figures apply only to the exact model, profile and cell sequence.
            display[name]["plans"] = {
                key: {
                    "path": row["path"],
                    "mean_m": round(row["symmetric_mean_m"], 2),
                    "pct100": round(row["jpl_to_plan"]["within_pct"]["100"], 2),
                }
                for key, row in report["routes"].items()
            }
        results["cases"][name] = report
    return results, display


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    inputs(args.folder, args.download)
    result, display = run(args.folder)
    args.output.mkdir(parents=True, exist_ok=True)
    for file, obj in (("contrast.json", result), ("perseverance.json", display)):
        (args.output / file).write_text(
            json.dumps(obj, allow_nan=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )

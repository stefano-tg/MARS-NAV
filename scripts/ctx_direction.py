"""Project local CTX gradients onto mapped travel and left-normal directions.

Offline diagnostics only. No changes to A* or to its limits.
"""

import argparse
import csv
import json
from itertools import pairwise
from pathlib import Path

import numpy as np

from backend.app.routing.science import VEHICLES
from scripts.analyze_multiscale_slope import split_segment
from scripts.compare_perseverance import CASES, cell, centers
from scripts.ctx_scale import CTX_HASH, NATIVE, grids, mission, verify

DOCS = Path(__file__).resolve().parents[1] / "docs" / "experiments"
INPUTS = {
    "scale.json": "57e213af44e17956d22f96357380c482be583847d3252f42aecea703611dd8e3",
    "waypoints.csv": "25e6cc7cc8b9595aa8953af53830ff76035a5451b641bf8f455e3655417301e7",
    "contrast.json": "62f8945174b63008cd4ed560b5f82c719c70a9b2e676ddba669ed48d2ab5faf5",
}
WINDOWS = (5, 20, 40)
ALONG = VEHICLES["science"].max_angle_deg
CROSS = (8, 12, 15)
MAXIMUM = 15
EPS = 1e-8


def gradients(grid):
    # Pixel rows run south. Compute derivatives per metre east and north.
    t = grid["transform"]
    if t.a <= 0 or t.e >= 0 or t.b or t.d:
        raise ValueError("Expected an east/north grid without rotation")
    north, east = np.gradient(grid["dem"], t.e, t.a)
    return east, north


def project(grad, direction):
    """Last dimension is east, north. Positive cross means rising to the left."""
    g = np.asarray(grad, dtype=float)
    d = np.asarray(direction, dtype=float)
    norm = np.linalg.norm(d, axis=-1)
    if not (np.isfinite(g).all() and np.isfinite(d).all() and (norm > EPS).all()):
        raise ValueError("Invalid gradient or undefined heading")
    u = d / norm[..., None]
    along = np.sum(g * u, axis=-1)
    left = u[..., 0] * g[..., 1] - u[..., 1] * g[..., 0]
    mag = np.linalg.norm(g, axis=-1)
    np.testing.assert_allclose(along**2 + left**2, mag**2, rtol=1e-12, atol=1e-14)
    return np.degrees(np.arctan(np.stack([mag, along, left], axis=-1)))


def linear_ref(part):
    delta = np.diff(part, axis=0)
    keep = np.r_[True, np.linalg.norm(delta, axis=1) > EPS]
    points = part[keep]
    return points, np.r_[
        0.0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))
    ]


def at(points, dist, s):
    return np.stack([np.interp(s, dist, c) for c in points.T], axis=-1)


def arrival(part, span):
    points, dist = linear_ref(part)
    used = min(span, float(dist[-1]))
    vec = points[-1] - at(points, dist, dist[-1] - used)
    return used, vec if np.linalg.norm(vec) > EPS else None


def flags(angles, cross=12):
    _, a, b = angles
    return ("L" if abs(a) > ALONG else "") + ("T" if abs(b) > cross else "") or "within"


def point_report(w, xy, parts, g, grad, previous):
    rows = []
    for i, (p, coord, old) in enumerate(zip(w, xy, previous, strict=True)):
        rc = cell(coord, g)
        angle = float(g["angle"][rc])
        if (
            p["RMC"] != old["rmc"]
            or abs(float(old["20m_deg"]) - angle) > 1e-5
            or not np.isfinite(angle)
        ):
            raise ValueError("C4 point mismatch")
        if angle <= MAXIMUM:
            continue
        if i == 0:
            raise ValueError("No incoming line for first point")
        part = parts[i - 1]
        error = float(np.linalg.norm(part[-1] - coord))
        if error > 0.05:
            raise ValueError("Incoming line inconsistent with endpoint")
        vec = np.array([v[rc] for v in grad], float)
        row = {
            "sol": p["sol"],
            "rmc": p["RMC"],
            "row20": rc[0],
            "col20": rc[1],
            "maximum_deg": angle,
            "drive_m": float(linear_ref(part)[1][-1]),
            "gap_m": error,
            "east_grade": vec[0],
            "north_grade": vec[1],
            "jpl_tilt": p["tilt"],
        }
        for window in WINDOWS:
            used, d = arrival(part, window)
            values = [used, None, None, None, None, "undefined"]
            if d is not None:
                angles = project(vec, d)
                np.testing.assert_allclose(angles[0], angle, atol=1e-5, rtol=0)
                values = [
                    used,
                    float(np.linalg.norm(d)),
                    float(np.degrees(np.arctan2(*d)) % 360),
                    angles[1],
                    angles[2],
                    flags(angles),
                ]
            for k, v in zip(
                ["arc_m", "chord_m", "azimuth_deg", "long_deg", "left_deg", "screen"],
                values,
                strict=True,
            ):
                row[f"{k}_{window}"] = v
        rows.append(row)
    return rows


def summarize_points(rows):
    def totals(subset, k):
        return {
            s: sum(r[f"screen_{k}"] == s for r in subset)
            for s in ("L", "T", "LT", "within", "undefined")
        }

    usable = [r for r in rows if all(r[f"screen_{k}"] != "undefined" for k in WINDOWS)]
    full = [r for r in usable if r["drive_m"] >= 20]

    def changed(population):
        return [
            r["sol"] for r in population if len({r[f"screen_{k}"] for k in WINDOWS}) > 1
        ]

    def sensitive(population):
        return {
            str(c): sum(
                bool(abs(r["long_deg_20"]) <= ALONG and abs(r["left_deg_20"]) <= c)
                for r in population
            )
            for c in CROSS
        }

    return {
        "n": len(rows),
        "distinct_cells": len({(r["row20"], r["col20"]) for r in rows}),
        "by_span": {str(k): totals(rows, k) for k in WINDOWS},
        "full_20m": totals(full, 20),
        "under_1m": [r["sol"] for r in usable if r["drive_m"] < 1],
        "changed_screen": changed(usable),
        "changed_joint_pass": [
            r["sol"]
            for r in usable
            if len({r[f"screen_{k}"] == "within" for k in WINDOWS}) > 1
        ],
        "joint_within_by_cross": sensitive(usable),
        "joint_within_full_20m": sensitive(full),
    }


def pieces(parts, g, span=None):
    """Cut every measured edge at pixel boundaries. Never bridge drives."""
    for part in parts:
        points, dist = linear_ref(part)
        for i, (a, b) in enumerate(pairwise(points)):
            delta = b - a
            walked = dist[i]
            for rc, length in split_segment(tuple(a), tuple(b), g["transform"]):
                if length <= EPS:
                    continue
                if not (0 <= rc[0] < g["rows"] and 0 <= rc[1] < g["cols"]):
                    raise ValueError("Outside CTX")
                d = delta
                if span is not None:
                    # A centered chord clipped to this drive at either end.
                    mid = walked + 0.5 * length
                    d = at(points, dist, min(dist[-1], mid + span / 2)) - at(
                        points, dist, max(0, mid - span / 2)
                    )
                walked += length
                yield rc, length, d


def summary(parts, g, grad, span=None):
    samples = list(pieces(parts, g, span))
    if not samples:
        raise ValueError("No nonzero linework")
    cells, weights, d = zip(*samples, strict=True)
    m, d = np.array(weights), np.array(d)
    rc = tuple(np.array(cells).T)
    slopes = np.stack([v[rc] for v in grad], axis=1)
    magnitude = g["angle"][rc]
    valid = (
        np.isfinite(slopes).all(1)
        & np.isfinite(magnitude)
        & (np.linalg.norm(d, axis=1) > EPS)
    )
    stats = {"length_m": float(m.sum()), "unknown_m": float(m[~valid].sum())}
    if not valid.any():
        raise ValueError("No direction or terrain data")
    m = m[valid]
    a = project(slopes[valid], d[valid])
    np.testing.assert_allclose(a[:, 0], magnitude[valid], atol=1e-5, rtol=0)

    def quant(series):
        v = np.abs(series)
        idx = np.argsort(v)
        c = np.cumsum(m[idx])
        return {
            "abs_p95_deg": float(v[idx[np.searchsorted(c, 0.95 * c[-1])]]),
            "abs_max_deg": float(v.max()),
        }

    def meters(mask):
        return float(m[mask].sum())

    blocked = magnitude[valid] > MAXIMUM
    longitudinal = np.abs(a[:, 1]) > ALONG
    transverse = np.abs(a[:, 2]) > 12
    stats.update(
        maximum=quant(a[:, 0]),
        longitudinal=quant(a[:, 1]),
        transverse=quant(a[:, 2]),
        maximum_gt15_m=meters(blocked),
        long_gt12_m=meters(longitudinal),
        transverse_gt12_m=meters(transverse),
        both_gt12_m=meters(longitudinal & transverse),
        inside15_either_gt12_m=meters(~blocked & (longitudinal | transverse)),
        outside15_both_le12_m=meters(blocked & ~(longitudinal | transverse)),
        outside15_long_only_m=meters(blocked & longitudinal & ~transverse),
        outside15_cross_only_m=meters(blocked & ~longitudinal & transverse),
        outside15_both_gt12_m=meters(blocked & longitudinal & transverse),
    )
    return stats


def secants(path, g):
    z = g["dem"][tuple(np.array(path).T)].astype(float)
    d = np.linalg.norm(np.diff(centers(path, g), axis=0), axis=1)
    if (d <= 0).any() or not np.isfinite(z).all():
        raise ValueError("Invalid planned path")
    return float(np.max(np.degrees(np.arctan(np.abs(np.diff(z)) / d))))


def run(native, folder):
    for f, h in INPUTS.items():
        verify(DOCS / f, h)
    archive = json.loads((DOCS / "scale.json").read_bytes())
    baseline = json.loads((DOCS / "contrast.json").read_bytes())
    with (DOCS / "waypoints.csv").open(encoding="utf-8", newline="") as src:
        previous = list(csv.DictReader(src))
    levels = grids(native)
    g = levels[NATIVE]
    grad = gradients(g)
    w, xy, parts = mission(folder)
    rows = point_report(w, xy, parts, g, grad, previous)
    out = {
        "native_sha256": CTX_HASH,
        "inputs": INPUTS,
        "source_jpl": archive["jpl"],
        "limits_deg": {"maximum": MAXIMUM, "long": ALONG, "cross_scenarios": CROSS},
        "points": summarize_points(rows),
        "jpl": {},
        "plans": {},
    }
    if len(rows) != archive["points"]["restricted"][NATIVE]:
        raise ValueError("Unexpected point set")
    idx = {p["RMC"]: i for i, p in enumerate(w)}
    for key, (a, b) in CASES.items():
        drives = parts[idx[a] : idx[b]]
        stats = out["jpl"][key] = {}
        for mode, span in (("edges", None), ("centered20", 20)):
            s = stats[mode] = summary(drives, g, grad, span)
            old = archive["fixed"][key][NATIVE]
            np.testing.assert_allclose(
                s["length_m"], old["length_m"], atol=1e-6, rtol=0
            )
            if not s["unknown_m"]:
                np.testing.assert_allclose(
                    s["maximum_gt15_m"], old["restricted_m"], atol=1e-6, rtol=0
                )
        v9 = baseline["cases"][key]["routes"]["v9/equilibrada"]
        stats["v9_plan"] = summary(
            [centers(v9["path"], levels["100m_sigma1"])], g, grad
        )
    for case, plans in archive["replanned"].items():
        out["plans"][case] = {}
        for scale, row in plans.items():
            grid = levels[scale]
            stats = summary([centers(row["path"], grid)], g, grad)
            stats["own_grid_max_abs_secant_deg"] = secants(row["path"], grid)
            if stats["own_grid_max_abs_secant_deg"] > ALONG + 1e-6:
                raise ValueError("A* control exceeded")
            np.testing.assert_allclose(
                stats["length_m"], row["length_m"], atol=1e-6, rtol=0
            )
            np.testing.assert_allclose(
                stats["maximum_gt15_m"],
                row["exposure"][NATIVE]["restricted_m"],
                atol=1e-6,
                rtol=0,
            )
            out["plans"][case][scale] = stats
    return out, rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("native", "nasa", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    report, rows = run(args.native, args.nasa)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "direction.json").write_text(
        json.dumps(report, allow_nan=False, indent=2) + "\n", encoding="utf-8"
    )
    with (args.output / "direction_points.csv").open(
        "w", encoding="utf-8", newline=""
    ) as dst:
        writer = csv.DictWriter(dst, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

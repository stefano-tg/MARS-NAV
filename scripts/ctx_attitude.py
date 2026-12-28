"""Compare a tangent-plane approximation to published Mars 2020 rover attitude.

Rover attitude is from PLACES telemetry. Cell lookup uses localized MMGIS points,
never the raw telemetry position. All tables are paired at the same sites.
"""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial.transform import Rotation

from scripts.compare_perseverance import SOURCES, cell
from scripts.ctx_direction import DOCS, INPUTS, arrival, gradients
from scripts.ctx_scale import CTX_HASH, NATIVE, RAW, V9, grids, mission, verify

TELEMETRY = "61b0963535816e00b5e708e15fb0bfdb5208e57c967b837de257ad767ae371c5"
SCALES = (V9, RAW, NATIVE)
TARGETS = ("pitch", "roll", "tilt")


def wrap(degrees):
    return (np.asarray(degrees) + 180) % 360 - 180


def vectors(rows, keys):
    a = np.array([[float(r[key]) for key in keys.split()] for r in rows])
    if not np.isfinite(a).all() or (a == -9999).any():
        raise ValueError("Missing PLACES or MMGIS value")
    return a


def rover_rows(path, by_pose):
    result = {}
    seen = set()
    with path.open(newline="", encoding="utf-8") as src:
        for r in csv.DictReader(src):
            if r["frame"] != "ROVER":
                continue
            key = r["site"] + "_" + r["drive"]
            idx = int(r["pose"]) if by_pose else -1
            if (key, idx) in seen:
                raise ValueError("Ambiguous RMC and pose")
            seen.add((key, idx))
            if key not in result or idx > int(result[key]["pose"]):
                result[key] = r
    return result


def angles(rows):
    """Independent format check of scalar-first source quaternions against Euler fields."""
    q = vectors(rows, "quat_v1 quat_v2 quat_v3 quat_s")
    np.testing.assert_allclose(np.linalg.norm(q, axis=1), 1.0, atol=2e-8, rtol=0)
    rot = Rotation.from_quat(q)
    ypr = rot.as_euler("ZYX", degrees=True)
    err = np.abs(wrap(ypr - vectors(rows, "yaw pitch roll")))
    if err.max() > 0.00051:
        raise ValueError("Quaternion and rounded Euler fields disagree")
    tilt = np.degrees(np.arccos(np.clip(rot.as_matrix()[:, 2, 2], -1, 1)))
    return np.column_stack((ypr, tilt)), float(err.max())


def plane(east, north, heading):
    """Euler angles in degrees under the rigid, coplanar contact hypothesis."""
    h = np.radians(heading)
    forward = east * np.sin(h) + north * np.cos(h)
    left = -east * np.cos(h) + north * np.sin(h)
    pitch = np.arctan(forward)
    roll = np.arctan(left * np.cos(pitch))
    tilt = np.arctan(np.hypot(east, north))
    return np.degrees(np.stack([pitch, roll, tilt], axis=-1))


def normal_error(east, north, quaternion):
    """Angular separation of the two downward normals in NED coordinates."""
    terrain = np.column_stack((north, east, np.ones_like(east)))
    terrain = terrain / np.linalg.norm(terrain, axis=1)[:, None]
    chassis = Rotation.from_quat(quaternion).as_matrix()[:, :, 2]
    return np.degrees(
        np.arctan2(
            np.linalg.norm(np.cross(terrain, chassis), axis=1),
            np.sum(terrain * chassis, axis=1),
        )
    )


def stats(pred, obs, weights=None):
    pred, obs = np.asarray(pred, float), np.asarray(obs, float)
    if pred.shape != obs.shape or pred.ndim != 2 or pred.shape[1] != 3 or not len(pred):
        raise ValueError("Expected paired n by 3 arrays")
    if not (np.isfinite(pred).all() and np.isfinite(obs).all()):
        raise ValueError("Unknown comparison value")

    def mean(x):
        return np.average(x, axis=0, weights=weights)

    delta = pred - obs
    x = pred - mean(pred)
    y = obs - mean(obs)
    den = np.sqrt(mean(x * x) * mean(y * y))
    out = {"n": len(pred)}
    for i, k in enumerate(TARGETS):
        out[k] = {
            "mae_deg": float(mean(abs(delta))[i]),
            "rmse_deg": float(np.sqrt(mean(delta**2)[i])),
            "bias_deg": float(mean(delta)[i]),
            "pearson": float(mean(x * y)[i] / den[i]) if den[i] > 1e-14 else None,
        }
    return out


def weights_for_cells(cells):
    keys = list(map(tuple, cells))
    freqs = Counter(keys)
    return np.array([1 / freqs[k] for k in keys])


def sample(grid, xy, smooth=False):
    if smooth:
        if not np.isfinite(grid["dem"]).all():
            raise ValueError("Smoothing here requires the full valid C4 coarse grid")
        grid = {**grid, "dem": gaussian_filter(grid["dem"], 1.0)}
    east, north = gradients(grid)
    cells = np.array([cell(p, grid) for p in xy])
    rc = tuple(cells.T)
    slope = np.column_stack((east[rc], north[rc])).astype(float)
    np.testing.assert_allclose(
        plane(*slope.T, 0.0)[:, 2], grid["angle"][rc], rtol=0, atol=1e-5
    )
    return cells, slope


def run(native, nasa):
    verify(nasa / "telemetry.csv", TELEMETRY)
    verify(nasa / "best_interp.csv", SOURCES["best_interp.csv"][1])
    verify(DOCS / "waypoints.csv", INPUTS["waypoints.csv"])
    w, xy, parts = mission(nasa)
    with (DOCS / "waypoints.csv").open(encoding="utf-8", newline="") as f:
        control = list(csv.DictReader(f))
    tele = rover_rows(nasa / "telemetry.csv", True)
    interp = rover_rows(nasa / "best_interp.csv", False)
    keep = []
    excluded = []
    for i, p in enumerate(w):
        r = tele.get(p["RMC"])
        reason = None
        if r is None:
            reason = "no_telemetry_rmc"
        elif int(r["sol"]) != p["sol"]:
            reason = "sol_mismatch"
        elif int(r["drive"]) % 2 or int(r["pose"]) % 2 or int(r["pose"]) < 0:
            reason = "dynamic_or_unknown"
        if reason:
            excluded.append([p["sol"], p["RMC"], reason])
        else:
            keep.append(i)
    idx = np.asarray(keep)
    mask = np.zeros(len(w), bool)
    mask[idx] = True
    matched = [tele[w[i]["RMC"]] for i in idx]
    pose, err = angles(matched)
    mm = vectors(w, "yaw pitch roll tilt")
    np.testing.assert_allclose(
        np.cos(np.radians(mm[:, 1])) * np.cos(np.radians(mm[:, 2])),
        np.cos(np.radians(mm[:, 3])),
        atol=1e-8,
        rtol=0,
    )
    np.testing.assert_allclose(
        wrap(np.degrees(vectors(w, "yaw_rad")[:, 0]) - mm[:, 0]), 0.0, atol=1e-5, rtol=0
    )
    shift = np.linalg.norm(vectors(matched, "easting northing") - xy[idx], axis=1)
    best_idx = np.array(
        [
            i
            for i, p in enumerate(w)
            if p["RMC"] in interp and int(interp[p["RMC"]]["sol"]) == p["sol"]
        ]
    )
    best, best_err = angles([interp[w[i]["RMC"]] for i in best_idx])
    source_gap = abs(wrap(mm[best_idx] - best))
    pose_gap = abs(wrap(mm[idx] - pose))
    out = {
        "inputs": {"telemetry": TELEMETRY, "native": CTX_HASH, "sources": SOURCES},
        "audit": {
            "mmgis": len(w),
            "excluded": excluded,
            "used": len(idx),
            "best_interp_pairs": len(best_idx),
            "quaternion_vs_fields_max_deg": err,
            "best_quaternion_vs_fields_max_deg": best_err,
            "max_abs_mmgis_minus_latest_deg": pose_gap.max(0).tolist(),
            "max_abs_mmgis_minus_interp_deg": source_gap.max(0).tolist(),
            "best_yaw_difference_over_10_sol": [
                w[i]["sol"] for i in best_idx[source_gap[:, 0] > 10]
            ],
            "raw_xy_vs_localized_median_m": float(np.median(shift)),
            "raw_xy_vs_localized_max_m": float(shift.max()),
        },
        "scales": {},
    }
    # Control heading from the earlier arrival-chord experiment.
    chord = np.full(len(w), np.nan)
    for i, part in enumerate(parts, 1):
        used, d = arrival(part, 20)
        if used >= 20 and d is not None:
            chord[i] = np.degrees(np.arctan2(*d)) % 360
    heading = pose[:, 0]
    observed = pose[:, 1:]
    eligible = np.isfinite(chord[idx])
    delta = abs(wrap(chord[idx][eligible] - heading[eligible]))
    out["arrival_control"] = {
        "n": len(delta),
        "over_90_deg": int((delta > 90).sum()),
        "median_abs_deg": float(np.median(delta)),
    }
    levels = grids(native)
    rows = [
        {
            "sol": p["sol"],
            "rmc": p["RMC"],
            "status": "paired" if mask[i] else "excluded",
            "mm_yaw": p["yaw"],
            "mm_pitch": p["pitch"],
            "mm_roll": p["roll"],
            "mm_tilt": p["tilt"],
        }
        for i, p in enumerate(w)
    ]
    for i, t, values in zip(idx, matched, pose, strict=True):
        rows[i].update(
            pose=int(t["pose"]),
            yaw=values[0],
            pitch=values[1],
            roll=values[2],
            tilt=values[3],
        )
    restricted = np.array([float(r["20m_deg"]) > 15 for r in control])
    groups = np.array([int(w[i]["site"]) for i in idx])
    out["audit"]["sites"] = len(np.unique(groups))
    quats = vectors(matched, "quat_v1 quat_v2 quat_v3 quat_s")
    equal = None
    for k in SCALES:
        cells, slopes = sample(levels[k], xy, k == V9)
        for j, (old, p) in enumerate(zip(control, w, strict=True)):
            suffix = "20" if k == NATIVE else "100"
            if old["rmc"] != p["RMC"] or tuple(cells[j]) != (
                int(old["row" + suffix]),
                int(old["col" + suffix]),
            ):
                raise ValueError("C4 registration mismatch")
        if k == V9:
            equal = weights_for_cells(cells[idx])
        e, n = slopes[idx].T
        pred = plane(e, n, heading)
        for i, v in zip(idx, pred, strict=True):
            rows[i].update({f"{k}_{a}": b for a, b in zip(TARGETS, v, strict=True)})
        sel = restricted[idx]
        best_est = plane(*slopes[best_idx].T, best[:, 0])
        mm_est = plane(*slopes.T, mm[:, 0])
        result = out["scales"][k] = {
            "unique_cells": len(set(map(tuple, cells[idx]))),
            "primary": stats(pred, observed),
            "equal_100m_cells": stats(pred, observed, equal),
            "restricted_20m": stats(pred[sel], observed[sel]),
            "other": stats(pred[~sel], observed[~sel]),
            "mmgis_all": stats(mm_est, mm[:, 1:]),
            "best_interp": stats(best_est, best[:, 1:]),
        }
        # Descriptive co-occurrence only. A chassis angle is not a hazard label.
        steep = pred[:, 2] > 15
        tilted = observed[:, 2] > 15
        result["above_15_deg"] = {
            "both": int((steep & tilted).sum()),
            "terrain_only": int((steep & ~tilted).sum()),
            "chassis_only": int((~steep & tilted).sum()),
            "neither": int((~steep & ~tilted).sum()),
        }
        normal = normal_error(e, n, quats)
        for i, angle in zip(idx, normal, strict=True):
            rows[i][f"{k}_normal_error"] = angle
        result["normal_deg"] = {
            "median": float(np.median(normal)),
            "p95": float(np.percentile(normal, 95)),
            "max": float(normal.max()),
            "max_sol": int(w[idx[np.argmax(normal)]]["sol"]),
            "over10": int((normal > 10).sum()),
        }
        result["abs_error"] = {
            target: {
                "over5": int((v > 5).sum()),
                "p95": float(np.percentile(v, 95)),
                "max": float(v.max()),
                "max_sol": int(w[idx[np.argmax(v)]]["sol"]),
            }
            for target, v in zip(TARGETS, abs(pred - observed).T, strict=True)
        }
        if k == V9:
            baseline = abs(pred - observed)
        if k == NATIVE:
            diff = abs(pred - observed) - baseline
            loo = np.stack(
                [np.mean(diff[groups != site], axis=0) for site in np.unique(groups)]
            )
            result["leave_site_out_mae_delta_native_minus_v9"] = {
                target: [float(x.min()), float(x.max())]
                for target, x in zip(TARGETS, loo.T, strict=True)
            }
            out["arrival_control"]["yaw"] = stats(pred[eligible], observed[eligible])
            out["arrival_control"]["chord"] = stats(
                plane(e[eligible], n[eligible], chord[idx][eligible]),
                observed[eligible],
            )
            # Local equirectangular scale on the same Mars sphere.
            ratio = np.cos(np.radians(18.4663)) / np.cos(
                np.radians([w[i]["lat"] for i in idx])
            )
            result["east_scale_sensitivity"] = stats(
                plane(e * ratio, n, heading), observed
            )
            # Check how much a one-cell horizontal shift matters. Never choose the best shift.
            gx, gy = gradients(levels[k])
            result["offsets"] = {}
            for dr, dc in ((-1, 0), (0, 1), (1, 0), (0, -1)):
                rc = tuple((cells[idx] + [dr, dc]).T)
                result["offsets"][f"{dr},{dc}"] = stats(
                    plane(gx[rc], gy[rc], heading), observed
                )
    out["flat_control"] = stats(np.zeros_like(observed), observed)
    return out, rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("native", "nasa", "output"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    result, rows = run(args.native, args.nasa)
    args.output.mkdir(exist_ok=True, parents=True)
    (args.output / "attitude.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    with (args.output / "attitude.csv").open("w", encoding="utf-8", newline="") as dst:
        writer = csv.DictWriter(
            dst,
            fieldnames=list(dict.fromkeys(k for r in rows for k in r)),
            lineterminator="\n",
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {k: f"{v:.6f}" if isinstance(v, float) else v for k, v in row.items()}
            )

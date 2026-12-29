"""Compare six HiRISE sampling scales using geographically blocked selection.

All outputs are retrospective diagnostics. No routes or engine limits are changed.
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from scripts.ctx_attitude import plane, stats, weights_for_cells
from scripts.hirise_compare import ARRAYS, LIMIT, derivative, overlap
from scripts.hirise_windows import DOCS, ORIGIN, C, H, M, locate, positions

STEPS = (1, 2, 3, 5, 10, 20)
WIDTH = 2000
BUFFER = 250
X0, Y0 = 4329000, 1143420
PRIOR = "984720e7f50f83527cb3e328b5ec943a8c412d6691cb66678160317f5a50a0be"


def rebin(z, index, xy, step, phase=0.0):
    """3x3 target block centered on the cell containing xy. Coordinates in CTX metres."""
    row, col = index
    x, y = xy
    origin_x = (ORIGIN["trn"][0] + col - H) * C
    origin_s = row - H - ORIGIN["trn"][1]

    def edges(coord, anchor):
        start = anchor + phase * step
        return start + step * (np.floor((coord - start) / step) + np.arange(-1, 3))

    wx = overlap(edges(x, X0), origin_x, C, len(z))
    wy = overlap(edges(-y, -Y0), origin_s, 1, len(z))
    block = wy @ np.nan_to_num(z) @ wx.T
    block[(wy @ (~np.isfinite(z)).astype(float) @ wx.T) > 0] = np.nan
    return block


def slopes(z, indices, xy, coslat, step, phase=0.0):
    blocks = np.stack(
        [rebin(*args, step, phase) for args in zip(z, indices, xy, strict=True)]
    )
    return derivative(blocks, coslat / C) / step


def splits(x, sites, offset=0):
    """Hold out whole strips, excluding their buffers and all shared rover sites."""
    zones = np.floor_divide(x - offset, WIDTH).astype(int)
    for key in np.unique(zones):
        left = int(key) * WIDTH + offset
        test = zones == key
        train = ((x < left - BUFFER) | (x >= left + WIDTH + BUFFER)) & ~np.isin(
            sites, sites[test]
        )
        if not train.any() or np.any(train & test):
            raise ValueError("No disjoint training region")
        yield left, train, test


def losses(terrain, observed):
    if (
        terrain.shape != (len(observed), len(STEPS))
        or not np.isfinite(terrain).all()
        or not np.isfinite(observed).all()
    ):
        raise ValueError("Expected finite paired scales")
    high = observed > LIMIT
    if not high.any() or high.all():
        raise ValueError("Need both chassis groups to select by balanced disagreement")
    mark = terrain > LIMIT
    return {
        "mae": np.abs(terrain - observed[:, None]).mean(axis=0),
        "balanced": ((~mark[high]).mean(axis=0) + mark[~high].mean(axis=0)) / 2,
    }


def counts(terrain, observed):
    a, b = terrain > LIMIT, observed > LIMIT
    missed = int((~a & b).sum())
    extra = int((a & ~b).sum())
    return {
        "n": len(a),
        "both": int((a & b).sum()),
        "chassis_only": missed,
        "terrain_only": extra,
        "neither": int((~a & ~b).sum()),
        "balanced": float((missed / b.sum() + extra / (~b).sum()) / 2)
        if b.any() and not b.all()
        else None,
    }


def report(pred, obs, weights):
    return {
        **stats(pred, obs),
        "counts": counts(pred[:, 2], obs[:, 2]),
        "equal_cell_mae": float(
            np.average(abs(pred[:, 2] - obs[:, 2]), weights=weights)
        ),
    }


def blocked(pred, obs, x, sites, weights, offset=0):
    chosen = {k: np.full(len(obs), -1, dtype=int) for k in ("mae", "balanced")}
    folds = []
    for left, train, test in splits(x, sites, offset):
        fit = losses(pred[train, :, 2], obs[train, 2])
        fold = {
            "west_m": left,
            "n_test": int(test.sum()),
            "n_train": int(train.sum()),
            "excluded": int((~(train | test)).sum()),
            "test_above": int((obs[test, 2] > LIMIT).sum()),
            "min_easting_gap_m": float(abs(x[train, None] - x[test]).min()),
            "test_mae_by_step": np.abs(pred[test, :, 2] - obs[test, 2, None])
            .mean(0)
            .tolist(),
        }
        for k, values in fit.items():
            j = int(np.argmin(values))
            chosen[k][test] = j
            fold[k] = {
                "step": STEPS[j],
                "training_loss": values.tolist(),
                "test_counts": counts(pred[test, j, 2], obs[test, 2]),
            }
        folds.append(fold)
    result = {"folds": folds}
    for k, idx in chosen.items():
        if (idx < 0).any():
            raise ValueError("Untested position")
        result[k] = report(pred[np.arange(len(idx)), idx], obs, weights)
    return result, chosen


def crosses(values):
    """-1 missing, 0 same side, 1 disagreement around the strict threshold."""
    high = values > LIMIT
    return np.where(
        np.isfinite(values).all(axis=1), high.any(axis=1) & (~high).any(axis=1), -1
    ).astype(int)


def audit_alert(flag, terrain, obs):
    diff = (terrain > LIMIT) != (obs > LIMIT)
    out = {}
    for v, name in [(-1, "unknown"), (0, "quiet"), (1, "alert")]:
        mask = flag == v
        out[name] = {
            **counts(terrain[mask], obs[mask]),
            "disagree": int(diff[mask].sum()),
            "mae": float(abs(terrain[mask] - obs[mask]).mean()) if mask.any() else None,
        }
    return out


def evaluate(path):
    rows = positions()
    with np.load(path, allow_pickle=False) as source:
        z = source["trn"]
        if (
            z.shape != (len(rows), 2 * H + 1, 2 * H + 1)
            or z.dtype != "<f4"
            or hashlib.sha256(z.tobytes()).hexdigest() != ARRAYS["trn"]
        ):
            raise ValueError("Unexpected HiRISE sample")
        z = z.astype(float)
    prior = DOCS / "hirise.csv"
    if hashlib.sha256(prior.read_bytes()).hexdigest() != PRIOR:
        raise ValueError("Check prior experiment")
    with prior.open(encoding="utf-8", newline="") as f:
        old = list(csv.DictReader(f))
    if [(r["sol"], r["rmc"]) for r in rows] != [(v["sol"], v["rmc"]) for v in old]:
        raise ValueError("Prior RMC sequence changed")

    def field(k):
        return np.array([float(r[k]) for r in rows])

    lon, lat, heading = field("lon_e"), field("lat_pc"), field("yaw")
    xy = np.column_stack((M * C * lon, M * lat))
    coslat = np.cos(np.radians(lat))
    indices = locate(rows, "trn")
    sites = np.array([int(r["rmc"].split("_")[0]) for r in rows])
    cells = np.column_stack((field("row20"), field("col20")))
    obs = np.column_stack([field(k) for k in ("pitch", "roll", "tilt")])
    ctx = np.column_stack([field("20m_" + k) for k in ("pitch", "roll", "tilt")])

    def project(g):
        return plane(*g.T, heading)

    native = project(derivative(z, coslat))

    def grids(phase):
        return np.stack(
            [native]
            + [project(slopes(z, indices, xy, coslat, s, phase)) for s in STEPS[1:]],
            axis=1,
        )

    pred = grids(0)
    shifted = grids(0.5)
    same = project(slopes(z, indices, xy, coslat, 1))
    for j, k in [(0, "trn"), (-1, "trn20")]:
        np.testing.assert_allclose(
            pred[:, j, 2],
            [float(r[k] or "nan") for r in old],
            atol=1e-6,
            rtol=0,
            equal_nan=True,
        )
    common = np.isfinite(pred).all(axis=(1, 2))
    weights = weights_for_cells(cells[common])
    result = {
        "steps_m": STEPS,
        "limit_deg": LIMIT,
        "buffer_m": BUFFER,
        "width_m": WIDTH,
        "sha256_trn": ARRAYS["trn"],
        "prior_sha256": PRIOR,
        "n": len(rows),
        "common": int(common.sum()),
        "spacing_valid": np.isfinite(pred[:, :, 2]).sum(0).tolist(),
        "sites": len(np.unique(sites[common])),
        "cells": len(np.unique(cells[common], axis=0)),
    }
    scores = result["paired"] = {"ctx": report(ctx[common], obs[common], weights)}
    for j, step in enumerate(STEPS):
        scores[str(step)] = report(pred[common, j], obs[common], weights)
    for offset, k in ((0, "blocked"), (WIDTH // 2, "shifted_bands")):
        result[k], choice = blocked(
            pred[common], obs[common], xy[common, 0], sites[common], weights, offset
        )
        if not offset:
            primary = choice
    # Phase comparisons always use the intersection of both support masks.
    phase = (
        common & np.isfinite(shifted).all(axis=(1, 2)) & np.isfinite(same).all(axis=1)
    )
    sensitivity = result["grid_sensitivity"] = {"n": int(phase.sum())}
    for j, s in enumerate(STEPS):
        comparison = same if j == 0 else shifted[:, j]
        a, b = pred[phase, j, 2], comparison[phase, 2]
        sensitivity[str(s)] = {
            "primary_mae": float(np.mean(abs(a - obs[phase, 2]))),
            "control_mae": float(np.mean(abs(b - obs[phase, 2]))),
            "threshold_flips": int(((a > LIMIT) != (b > LIMIT)).sum()),
        }
    # An alert depends only on terrain. Never use the observed angle here.
    around = np.column_stack(
        [
            project(derivative(z, coslat, i, j))[:, 2]
            for i in (-1, 0, 1)
            for j in (-1, 0, 1)
        ]
    )
    flags = {"scale": crosses(pred[:, :, 2]), "neighbor": crosses(around)}
    flags["either"] = np.where(
        (flags["scale"] < 0) | (flags["neighbor"] < 0),
        -1,
        np.maximum(flags["scale"], flags["neighbor"]),
    )
    selected = {
        k: pred[common][np.arange(common.sum()), v, 2] for k, v in primary.items()
    }
    result["warnings"] = {
        name: {
            k: audit_alert(flag[common], angle, obs[common, 2])
            for k, angle in {"ctx": ctx[common, 2], **selected}.items()
        }
        for name, flag in flags.items()
    }
    # Exploratory checks after inspecting the six scales. Never used for fitting.
    sol = field("sol")[common].astype(int)
    review = flags["scale"][common] == 1
    error = abs(selected["mae"] - obs[common, 2])
    mismatch = (selected["mae"] > LIMIT) != (obs[common, 2] > LIMIT)
    result["posthoc"] = {
        "without_scale_alert_disagreement_sol": sol[mismatch & ~review].tolist(),
        "absolute_error_over_5_deg": int((error > 5).sum()),
        "over_5_deg_without_scale_alert": int(((error > 5) & ~review).sum()),
        "max_abs_deg": float(error.max()),
        "max_sol": int(sol[error.argmax()]),
        "p95_abs_deg": float(np.percentile(error, 95)),
    }
    table = []
    pos = 0
    for i, row in enumerate(rows):
        out = {
            "sol": row["sol"],
            "rmc": row["rmc"],
            "sector_west_m": int(xy[i, 0] // WIDTH) * WIDTH,
            "common": int(common[i]),
            "chassis": obs[i, 2],
            "ctx": ctx[i, 2],
        }
        out.update({f"h{s}": pred[i, j, 2] for j, s in enumerate(STEPS)})
        out.update({k: int(v[i]) for k, v in flags.items()})
        for k, idx in primary.items():
            out[k + "_m"] = STEPS[idx[pos]] if common[i] else ""
            out[k + "_deg"] = selected[k][pos] if common[i] else ""
        pos += int(common[i])
        table.append(
            {
                k: (f"{v:.6f}" if np.isfinite(v) else "") if isinstance(v, float) else v
                for k, v in out.items()
            }
        )
    return result, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("windows", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    summary, table = evaluate(args.windows)
    args.output.mkdir(exist_ok=True, parents=True)
    (args.output / "terrain_scales.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    with (args.output / "terrain_scales.csv").open(
        "w", encoding="utf-8", newline=""
    ) as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)

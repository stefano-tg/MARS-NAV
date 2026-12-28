"""Paired terrain vs chassis comparison. Preserve the original CTX-defined subset."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from scripts.ctx_attitude import normal_error, plane, stats, weights_for_cells
from scripts.hirise_windows import HASHES, ORIGIN, C, H, M, locate, positions

ARRAYS = {
    "trn": "c89eaaaa432dad14caef98fbf38c1f0d26c63f6ca05769c5e153304c495c1e84",
    "places": "0113ffba4fdf71fd2781c44accc4914caded8a7b7d5ccae2d39c89f647dc95a2",
}
LIMIT = 15.0


def derivative(patches, east_step, dr=0, dc=0, step=1):
    """Central difference. North is the direction of decreasing row indices."""
    h = patches.shape[1] // 2
    r, c = h + dr, h + dc
    if min(r, c) < step or max(r, c) + step > 2 * h:
        raise ValueError("Stencil outside window")
    e = (patches[:, r, c + step] - patches[:, r, c - step]) / (2 * step * east_step)
    n = (patches[:, r - step, c] - patches[:, r + step, c]) / (2 * step)
    return np.where(
        np.isfinite(patches[:, r, c, None]), np.column_stack((e, n)), np.nan
    )


def overlap(edges, origin, width, count):
    """Fraction of each target interval occupied by each source pixel."""
    left = origin + np.arange(count) * width
    a, b = edges[:-1, None], edges[1:, None]
    weights = np.maximum(0, np.minimum(b, left + width) - np.maximum(a, left)) / (b - a)
    np.testing.assert_allclose(weights.sum(1), 1, rtol=0, atol=1e-8)
    return weights / weights.sum(1, keepdims=True)


def aggregate(patch, rc, ctx_rc):
    # Both projections use the same sphere, central meridian and latitude origin.
    # Convert only x. Work in the projected CTX plane, y increasing south here.
    y0 = (rc[0] - H) - ORIGIN["trn"][1]
    x0 = (rc[1] - H + ORIGIN["trn"][0]) * C
    yedges = -1143420 + 20 * (ctx_rc[0] + np.arange(-1, 3))
    xedges = 4329000 + 20 * (ctx_rc[1] + np.arange(-1, 3))
    wx = overlap(xedges, x0, C, len(patch))
    wy = overlap(yedges, y0, 1, len(patch))
    missing = (wy @ (~np.isfinite(patch)).astype(float) @ wx.T) > 0
    block = wy @ np.nan_to_num(patch) @ wx.T
    block[missing] = np.nan
    return block


def summarize(pred, obs, normal):
    result = stats(pred, obs)
    a, b = pred[:, 2] > LIMIT, obs[:, 2] > LIMIT
    result["above_15"] = {
        "both": int(sum(a & b)),
        "terrain_only": int(sum(a & ~b)),
        "chassis_only": int(sum(~a & b)),
        "neither": int(sum(~a & ~b)),
    }
    result["normal_deg"] = {
        "median": float(np.median(normal)),
        "p95": float(np.percentile(normal, 95)),
        "over10": int(sum(normal > 10)),
    }
    return result


def run(path):
    rows = positions()
    with np.load(path, allow_pickle=False) as src:
        grids = {}
        for key, digest in ARRAYS.items():
            values = src[key]
            dim = 2 * H + 1 if key == "trn" else 3
            if (
                values.shape != (len(rows), dim, dim)
                or values.dtype != "<f4"
                or hashlib.sha256(values.tobytes()).hexdigest() != digest
            ):
                raise ValueError("Changed window data")
            grids[key] = values.astype(float)

    def col(k):
        return np.array([float(r[k]) for r in rows])

    lat = col("lat_pc")
    lon = col("lon_e")
    coslat = np.cos(np.radians(lat))
    ij = locate(rows, "trn")
    coarse = np.floor(
        np.column_stack(((1143420 - lat * M) / 20, (lon * M * C - 4329000) / 20))
    ).astype(int)
    np.testing.assert_array_equal(coarse, np.column_stack((col("row20"), col("col20"))))
    h = grids["trn"]
    blocks = np.array([aggregate(*args) for args in zip(h, ij, coarse, strict=True)])
    gradients = {
        "trn": derivative(h, coslat),
        "places": derivative(grids["places"], coslat / C),
        "trn20": derivative(blocks, coslat / C) / 20,
    }
    heading = col("yaw")
    obs = np.column_stack([col(k) for k in ("pitch", "roll", "tilt")])
    quat = Rotation.from_euler(
        "ZYX", np.column_stack((heading, obs[:, :2])), degrees=True
    ).as_quat()
    pred = {
        "ctx": np.column_stack([col("20m_" + k) for k in ("pitch", "roll", "tilt")])
    }
    normals = {"ctx": col("20m_normal_error")}
    for k, g in gradients.items():
        pred[k] = plane(*g.T, heading)
        normals[k] = normal_error(*g.T, quat)
    # Keep published CTX values as the baseline. Also quantify the scale correction.
    prior = pred["ctx"]
    p, r = np.radians(prior[:, :2].T)
    f, l = np.tan(p), np.tan(r) / np.cos(p)
    psi = np.radians(heading)
    e = f * np.sin(psi) - l * np.cos(psi)
    n = f * np.cos(psi) + l * np.sin(psi)
    pred["ctx_local"] = plane(e * C / coslat, n, heading)
    normals["ctx_local"] = normal_error(e * C / coslat, n, quat)
    focus = (obs[:, 2] > LIMIT) & (prior[:, 2] <= LIMIT)
    valid = {k: np.isfinite(v).all(axis=1) for k, v in pred.items()}
    common = np.logical_and.reduce(list(valid.values()))
    # Conservative screening rectangles from the USGS Jezero_CR north/south XML.
    west = (
        (lon >= 77.2233) & (lon <= 77.3352) & (lat >= 18.4779) & (lat <= 18.6642)
    ) | ((lon >= 77.2413) & (lon <= 77.3492) & (lat >= 18.3732) & (lat <= 18.5259))
    masks = {
        "all": np.ones(len(rows), bool),
        "focus": focus,
        "common": common,
        "common_focus": common & focus,
        "common_other": common & ~focus,
        "common_outside_cr_boxes": common & ~west,
        "common_in_cr_boxes": common & west,
    }
    summary = {"sources": HASHES, "window_sha256": ARRAYS, "n": len(rows), "groups": {}}
    for group, mask in masks.items():
        out = summary["groups"][group] = {}
        for k, v in pred.items():
            take = mask & valid[k]
            if np.any(take):
                out[k] = summarize(v[take], obs[take], normals[k][take])
    # Changes in either direction matter, even outside the CTX-selected cases.
    chassis = obs[:, 2] > LIMIT
    old = prior[:, 2] > LIMIT
    high = pred["trn"][:, 2] > LIMIT

    def sols(mask):
        return [
            int(r["sol"]) for r, keep in zip(rows, common & mask, strict=True) if keep
        ]

    summary["paired_changes"] = {
        "above_chassis_trn_only": sols(chassis & ~old & high),
        "above_chassis_ctx_only": sols(chassis & old & ~high),
        "above_chassis_neither": sols(chassis & ~old & ~high),
        "trn_larger_error_focus": sols(
            focus & (abs(pred["trn"][:, 2] - obs[:, 2]) > abs(prior[:, 2] - obs[:, 2]))
        ),
    }
    weights = weights_for_cells(coarse[common])
    sites = np.array([int(r["rmc"].split("_")[0]) for r in rows])[common]
    sensitivity = summary["sensitivity"] = {
        "cells": len(set(map(tuple, coarse[common]))),
        "sites": len(np.unique(sites)),
    }
    for key in pred:
        diff = abs(pred[key][common, 2] - obs[common, 2])
        delta = diff - abs(prior[common, 2] - obs[common, 2])
        loo = [float(np.mean(delta[sites != site])) for site in np.unique(sites)]
        sensitivity[key] = {
            "equal_ctx_cell_mae": float(np.average(diff, weights=weights)),
            "omit_one_site_delta_mae_vs_ctx": [min(loo), max(loo)],
        }
    shifts = np.array(
        [
            plane(*derivative(h, coslat, i, j).T, heading)[:, 2]
            for i in (-1, 0, 1)
            for j in (-1, 0, 1)
        ]
    )
    complete = np.isfinite(shifts).all(0)
    above = (shifts > LIMIT).sum(0)
    summary["neighborhood"] = {}
    for name, mask in (("all", complete), ("focus", complete & focus)):
        summary["neighborhood"][name] = {
            "n": int(mask.sum()),
            "always_above": int(sum(mask & (above == 9))),
            "always_at_most": int(sum(mask & (above == 0))),
            "crosses": int(sum(mask & (above > 0) & (above < 9))),
        }
    ids = focus & valid["trn"]
    summary["focus_trn"] = {
        "closer": int(
            sum(
                abs(pred["trn"][ids, 2] - obs[ids, 2])
                < abs(prior[ids, 2] - obs[ids, 2])
            )
        ),
        "unique_cells": len(set(map(tuple, ij[ids]))),
        "in_cr_boxes": int(sum(ids & west)),
    }
    summary["outside_trn"] = int(
        sum((ij[:, 0] < 0) | (ij[:, 1] < 0) | (ij[:, 0] >= 21488) | (ij[:, 1] >= 21400))
    )
    table = []
    for i, row in enumerate(rows):
        rec = {key: row[key] for key in ("sol", "rmc", "lon_e", "lat_pc")}
        rec.update(
            focus=int(focus[i]),
            cr_box=int(west[i]),
            tilt=obs[i, 2],
            ctx=prior[i, 2],
            trn=pred["trn"][i, 2],
            trn20=pred["trn20"][i, 2],
            places=pred["places"][i, 2],
            trn_pitch=pred["trn"][i, 0],
            trn_roll=pred["trn"][i, 1],
            trn_normal=normals["trn"][i],
            above_of_9=int(above[i]) if complete[i] else "",
        )
        table.append(
            {
                k: (f"{v:.6f}" if np.isfinite(v) else "") if isinstance(v, float) else v
                for k, v in rec.items()
            }
        )
    return summary, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("windows", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result, rows = run(args.windows)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "hirise.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    for name, subset in [
        ("hirise", rows),
        ("hirise_21", [r for r in rows if r["focus"]]),
    ]:
        with (args.output / (name + ".csv")).open(
            "w", encoding="utf-8", newline=""
        ) as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(subset)

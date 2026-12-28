"""Controlled A* trial at native resolution. The direction check can only veto a step."""

import argparse
import json
from hashlib import sha256
from math import hypot, radians, tan
from pathlib import Path

import numpy as np

from backend.app.routing.engine import NEIGHBORS, calculate_route
from backend.app.routing.science import VEHICLES
from scripts.compare_perseverance import CASES, Curve, centers
from scripts.ctx_direction import ALONG, DOCS, INPUTS, gradients, secants, summary
from scripts.ctx_scale import NATIVE, PROFILE, grids, mission, verify


def make_filter(g, grad, cross):
    """The sign of both components flips on reversal. Four undirected masks suffice."""
    if not 0 <= cross < 90:
        raise ValueError("Invalid lateral threshold")
    gx, gy = grad
    # Double precision for comparison with projected gradients in ctx_direction.
    gx, gy = gx.astype(float), gy.astype(float)
    t = g["transform"]
    masks = {}
    for dr, dc in NEIGHBORS:
        if (dr, dc) in masks:
            continue
        dx, dy = dc * t.a, dr * t.e
        norm = hypot(dx, dy)
        u, v = dx / norm, dy / norm
        mask = (np.abs(gx * u + gy * v) <= tan(radians(ALONG))) & (
            np.abs(-gx * v + gy * u) <= tan(radians(cross))
        )
        masks[(dr, dc)] = masks[(-dr, -dc)] = mask

    def allowed(r, c, i, j):
        mask = masks[i - r, j - c]
        return bool(mask[r, c] and mask[i, j])

    return allowed


def trial(g, grad, anchor, gate, cross, actual):
    t = g["transform"]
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
            step_filter=gate,
        )
    except RuntimeError as exc:
        if not str(exc).startswith("No existe una ruta transitable"):
            raise
        return {"status": "no_path"}, None
    path = centers(route.path, g)
    a = summary([path], g, grad)
    a.update(
        status="ok",
        ascent_m=route.ascent_m,
        descent_m=route.descent_m,
        max_secant_deg=secants(route.path, g),
        cost=route.total_cost,
        path_hash=sha256(
            json.dumps(route.path, separators=(",", ":")).encode()
        ).hexdigest(),
        vertices=len(route.path),
    )
    if a["maximum_gt15_m"] or a["unknown_m"] or a["max_secant_deg"] > ALONG + 1e-6:
        raise ValueError("Original control violated")
    if gate is not None and (
        a["longitudinal"]["abs_max_deg"] > ALONG + 1e-6
        or a["transverse"]["abs_max_deg"] > cross + 1e-6
    ):
        raise ValueError("Experimental filter violated")
    if actual is not None:
        line = Curve([path])
        f, b = actual.towards(line), line.towards(actual)
        a.update(
            jpl_within_100_pct=f["within_pct"]["100"],
            symmetric_mean_m=(f["mean_m"] + b["mean_m"]) / 2,
        )
    return a, route.path


def run(native, nasa):
    verify(DOCS / "scale.json", INPUTS["scale.json"])
    archived = json.loads((DOCS / "scale.json").read_bytes())["replanned"]
    g = grids(native)[NATIVE]
    grad = gradients(g)
    w, _, parts = mission(nasa)
    idx = {p["RMC"]: i for i, p in enumerate(w)}
    refs = {k: Curve(parts[idx[a] : idx[b]]) for k, (a, b) in CASES.items()}
    out = {key: {} for key in archived}
    for cross in (None, 12, 8):
        gate = None if cross is None else make_filter(g, grad, cross)
        label = "control" if cross is None else f"cross_{cross}"
        for key, entries in archived.items():
            ref = entries[NATIVE]
            anchor = [tuple(x) for x in ref["cells"]]
            result, path = trial(g, grad, anchor, gate, cross, refs.get(key))
            if gate is None:
                np.testing.assert_array_equal(path, ref["path"])
            elif (
                path is not None and result["cost"] + 1e-6 < out[key]["control"]["cost"]
            ):
                raise ValueError(
                    "Additional constraint improved the unmodified optimum"
                )
            if gate is not None and path is not None:
                result["path"] = path
            out[key][label] = result
            print(key, label, result["status"], result.get("length_m"), flush=True)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("native", "nasa", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    report = run(args.native, args.nasa)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "direction_replan.json").write_text(
        json.dumps(report, allow_nan=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )

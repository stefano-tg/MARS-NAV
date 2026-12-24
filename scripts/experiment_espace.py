"""Isolate cost changes, then compare vehicles and Aeb on the V9 grid."""

import json

from backend.app.routing.engine import PROFILES, calculate_route
from backend.app.routing.science import diagnostics, geology
from backend.app.v9_api import PlanRequest, data, solve
from scripts.experiment_c1 import CASES, HASHES, read_grid


def run():
    # Reject accidental use of another version of the regional products.
    for kind in HASHES:
        read_grid(kind)
    d = data()
    geo = geology()
    rows = []
    start, end = CASES["reference"]
    for model in ("v9", "grade_matched", "grade_guide", "grade_down", "scientific"):
        for p in PROFILES:
            r = calculate_route(
                d["risk"],
                d["dem"],
                start,
                end,
                d["xres"],
                d["yres"],
                p,
                cost_model=model,
            )
            diag = diagnostics(r.path, d, geo)
            rows.append(
                {
                    "model": model,
                    "profile": p,
                    "distance_m": round(r.distance_m, 3),
                    "ascent_m": round(r.ascent_m, 3),
                    "descent_m": round(r.descent_m, 3),
                    "max_abs_angle_deg": round(diag["max_abs_angle_deg"], 4),
                    "p95_abs_angle_deg": round(diag["p95_abs_angle_deg"], 4),
                    "expanded_nodes": r.expanded_nodes,
                }
            )
    missions = []
    for name, pair, vehicles in [
        ("reference", (start, end), ("science", "scout", "cargo", "eva")),
        ("aeb_example", ((483, 210), (483, 220)), ("science",)),
    ]:
        for vehicle in vehicles:
            for penalize in [False, True] if name == "aeb_example" else [False]:
                req = PlanRequest(
                    points=[{"row": r, "col": c} for r, c in pair],
                    vehicle=vehicle,
                    equipment_kg=2.6,
                    penalize_aeb=penalize,
                )
                p = (
                    "conservadora"
                    if penalize or name == "aeb_example"
                    else "equilibrada"
                )
                result = solve(pair, p, d, req)
                # Timings are environment-dependent. Keep them in live API responses only.
                result["stats"].pop("runtime_ms")
                missions.append(
                    {
                        "case": name,
                        "points": pair,
                        "profile": p,
                        "model": result["model"],
                        "stats": result["stats"],
                        "resources": result["resources"],
                    }
                )
    return {
        "source_sha256": HASHES,
        "reference_cells": [start, end],
        "no_vehicle_limit": rows,
        "constrained": missions,
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))

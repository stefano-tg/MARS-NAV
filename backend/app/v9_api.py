"""Independent route-planning V9 endpoints; leaves existing 2-km API untouched."""

import itertools
from functools import lru_cache
from math import hypot
from pathlib import Path
from typing import Literal

import numpy as np
import rasterio
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.app.routing.engine import calculate_route
from backend.app.routing.science import (
    VEHICLES,
    cost_parameters,
    diagnostics,
    geology,
    resources,
)

router = APIRouter(prefix="/v9", tags=["V9 CTX regional planning"])
ROOT = Path(__file__).resolve().parents[2]
DEM = ROOT / "data/processed/jezero_regional/jezero_ctx_dem_route_100m.tif"
RISK = ROOT / "data/processed/jezero_regional/jezero_ctx_risk_route_100m.tif"
MAPS = ROOT / "frontend/public/maps"
PROFILES = ("corta", "equilibrada", "conservadora")


class Cell(BaseModel):
    row: int = Field(ge=0)
    col: int = Field(ge=0)


class PlanRequest(BaseModel):
    points: list[Cell] = Field(min_length=2, max_length=5)
    profile: Literal["corta", "equilibrada", "conservadora"] = "equilibrada"
    stop_minutes: float = Field(default=0, ge=0, le=240)
    walking_speed_m_per_min: float = Field(default=35, gt=0, le=100)
    # Omitting vehicle retains V9 routing. Explicit vehicle opts into research mode.
    vehicle: Literal["science", "scout", "cargo", "eva"] | None = None
    equipment_kg: float = Field(default=0, ge=0, allow_inf_nan=False)
    instrument_kw: float = Field(default=0, ge=0, allow_inf_nan=False)
    penalize_aeb: bool = False


@lru_cache(maxsize=1)
def data():
    if not DEM.exists() or not RISK.exists():
        raise FileNotFoundError("Ejecuta python scripts/build_v9_ctx.py")
    with rasterio.open(DEM) as d, rasterio.open(RISK) as r:
        if (
            d.shape != r.shape
            or not d.transform.almost_equals(r.transform)
            or d.crs != r.crs
        ):
            raise ValueError("DEM y riesgo V9 no coinciden")
        dem = d.read(1, masked=True).filled(np.nan).astype("float32")
        risk = r.read(1)
        return {
            "dem": dem,
            "risk": risk,
            "rows": d.height,
            "cols": d.width,
            "xres": abs(d.res[0]),
            "yres": abs(d.res[1]),
            "bounds": list(d.bounds),
            "transform": d.transform,
            "crs": d.crs,
        }


@router.get("/map/meta")
def meta():
    try:
        d = data()
    except (FileNotFoundError, ValueError) as e:
        raise HTTPException(503, str(e))
    return {
        "crs_wkt": d["crs"].to_wkt(),
        "affine_gdal": d["transform"].to_gdal(),
        "research_vehicles": list(VEHICLES),
        "rows": d["rows"],
        "cols": d["cols"],
        "pixel_size_m": d["xres"],
        "pixel_size_y_m": d["yres"],
        "extent": "regional CTX ~89 x 101 km",
        "base_image": "/maps/jezero_ctx_ortho_v9.png",
        "risk_image": "/maps/jezero_ctx_risk_v9.png",
        "coordinate_system": "local pixel [col,rows-row]",
        "warning": "CTX ortho con la misma proyeccion marciana; escala regional ~100m/celda; sin validacion operativa",
    }


@router.get("/health")
def health():
    try:
        d = data()
        return {"status": "ok", "grid": [d["rows"], d["cols"]]}
    except (FileNotFoundError, ValueError) as e:
        raise HTTPException(503, str(e))


def check_point(p, d):
    r, c = p.row, p.col
    if not (0 <= r < d["rows"] and 0 <= c < d["cols"]):
        raise HTTPException(422, f"Punto fuera de la rejilla: ({r},{c})")
    if int(d["risk"][r, c]) not in (1, 2, 3) or not np.isfinite(d["dem"][r, c]):
        raise HTTPException(
            422, f"Punto restringido o sin datos: ({r},{c}). Selecciona otro."
        )


def make_profile(path, d):
    samples = []
    cum = 0.0
    last = None
    stride = max(1, (len(path) - 1) // 450)
    for i, (r, c) in enumerate(path):
        elev = float(d["dem"][r, c])
        if last is not None:
            cum += hypot((r - last[0]) * d["yres"], (c - last[1]) * d["xres"])
        if i % stride == 0 or i == len(path) - 1:
            samples.append(
                {
                    "distance_m": round(cum, 2),
                    "elevation_m": round(elev, 2),
                    "row": r,
                    "col": c,
                }
            )
        last = (r, c)
    return samples


def options(req, d):
    if req.vehicle is None:
        if req.penalize_aeb or req.equipment_kg or req.instrument_kw:
            raise HTTPException(
                422, "Seleccione un vehículo para el modelo experimental."
            )
        return {}, None
    try:
        geo = geology()
    except (OSError, ValueError, KeyError):
        geo = None
    if geo is not None and (
        geo.ids.shape != d["dem"].shape
        or d["crs"]
        != rasterio.crs.CRS.from_proj4(
            "+proj=eqc +lat_ts=18.4663 +lon_0=0 +R=3396190 +units=m"
        )
        or not np.allclose(
            d["transform"].to_gdal(),
            (4329000, 99.91031390134529, 0, 1143420, 0, -99.94082840236686),
            atol=1e-6,
            rtol=0,
        )
    ):
        geo = None
    if geo is None and req.penalize_aeb:
        raise HTTPException(503, "No hay una máscara Aeb verificada para esta rejilla.")
    return {
        "cost_model": "scientific",
        "max_abs_grade": VEHICLES[req.vehicle].grade_limit,
        "aeb_mask": geo.aeb if req.penalize_aeb else None,
    }, geo


def solve(points, profile, d, req=None):
    opts, geo = options(req, d) if req else ({}, None)
    expanded = 0
    runtime = cost = 0.0
    legs = []
    whole = []
    total = ascent = descent = 0.0
    risk_dist = {1: 0.0, 2: 0.0, 3: 0.0}
    for idx, (a, b) in enumerate(itertools.pairwise(points)):
        try:
            result = calculate_route(
                d["risk"], d["dem"], a, b, d["xres"], d["yres"], profile, **opts
            )
        except ValueError as e:
            raise HTTPException(422, str(e))
        except RuntimeError as e:
            raise HTTPException(409, str(e))
        expanded += result.expanded_nodes
        runtime += result.runtime_ms
        cost += result.total_cost
        path = result.path
        legs.append(
            {
                "index": idx + 1,
                "distance_m": round(result.distance_m, 2),
                "ascent_m": round(result.ascent_m, 2),
                "descent_m": round(result.descent_m, 2),
            }
        )
        whole.extend(path if not whole else path[1:])
        total += result.distance_m
        ascent += result.ascent_m
        descent += result.descent_m
        for key, val in result.distance_by_risk_m.items():
            risk_dist[key] += val
    percentages = {
        str(k): round(100 * v / total, 2) if total else 0.0
        for k, v in risk_dist.items()
    }
    response = {
        "profile": profile,
        "path": whole,
        "legs": legs,
        "stats": {
            "distance_m": round(total, 2),
            "ascent_m": round(ascent, 2),
            "descent_m": round(descent, 2),
            "risk_percent": percentages,
        },
        "samples": make_profile(whole, d),
    }

    if opts:
        response["model"] = cost_parameters(profile, req.penalize_aeb)
        response["stats"].update(
            diagnostics(whole, d, geo),
            expanded_nodes=expanded,
            runtime_ms=runtime,
            weighted_cost_m=cost,
        )
        response["resources"] = resources(
            req.vehicle,
            total,
            ascent,
            req.equipment_kg,
            req.stop_minutes * (len(points) - 2),
            req.instrument_kw,
        )
    return response


@router.post("/routes/mission")
def mission(req: PlanRequest):
    try:
        d = data()
    except (FileNotFoundError, ValueError) as e:
        raise HTTPException(503, str(e))
    for p in req.points:
        check_point(p, d)
    points = [(p.row, p.col) for p in req.points]
    obj = solve(points, req.profile, d, req)
    speed = (
        VEHICLES[req.vehicle].speed_m_min
        if req.vehicle
        else req.walking_speed_m_per_min
    )
    # Assumption shown to user: simple speed; NOT EVA travel time prediction.
    moving = (
        obj["resources"]["travel_min"]
        if req.vehicle
        else obj["stats"]["distance_m"] / speed
    )
    obj.update(
        {
            "points": [[a, b] for a, b in points],
            "time_model": {
                "travel_min": round(moving, 1),
                "stop_min": req.stop_minutes * (len(points) - 2),
                "total_min": round(moving + req.stop_minutes * (len(points) - 2), 1),
                "assumed_speed_m_min": speed,
                "stop_minutes_each": req.stop_minutes,
            },
            "warning": "Exploratory CTX planning (~100 m). Image alignment residuals unmeasured. No operational validation.",
        }
    )
    return obj


@router.post("/routes/compare")
def compare(req: PlanRequest):
    try:
        d = data()
    except (FileNotFoundError, ValueError) as e:
        raise HTTPException(503, str(e))
    for p in req.points:
        check_point(p, d)
    points = [(p.row, p.col) for p in req.points]
    profiles = {p: solve(points, p, d, req) for p in PROFILES}
    return {
        "profiles": profiles,
        "points": [[a, b] for a, b in points],
        "warning": "Exploratory CTX planning (~100 m). Vehicle assumptions are hypothetical. Unmapped geology is unknown.",
    }

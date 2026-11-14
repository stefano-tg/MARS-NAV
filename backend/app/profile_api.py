"""Perfil topografico experimental para MARS NAV.
Las pendientes por segmento se obtienen del DEM sin suavizado.
"""
from pathlib import Path
from math import atan2, degrees, hypot
from typing import Literal

import numpy as np
import rasterio
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.app.routing.engine import calculate_route

router = APIRouter(prefix="/routes", tags=["Perfil topografico"])
BASE = Path(__file__).resolve().parents[2]
DATA = BASE / "data" / "processed"
DEM_PATH = DATA / "jezero_dem_2km.tif"
RISK_PATH = DATA / "jezero_risk_map.tif"


class ProfileRequest(BaseModel):
    start_row: int = Field(ge=0)
    start_col: int = Field(ge=0)
    goal_row: int = Field(ge=0)
    goal_col: int = Field(ge=0)
    profile: Literal["corta", "equilibrada", "conservadora"] = "equilibrada"


@router.post("/profile")
def route_profile(request: ProfileRequest):
    if not DEM_PATH.exists() or not RISK_PATH.exists():
        raise HTTPException(status_code=503, detail="Faltan los rasters procesados de Jezero")

    with rasterio.open(DEM_PATH) as dem_src, rasterio.open(RISK_PATH) as risk_src:
        if (dem_src.shape != risk_src.shape or
                not dem_src.transform.almost_equals(risk_src.transform) or
                dem_src.crs != risk_src.crs):
            raise HTTPException(status_code=500, detail="DEM y mapa de riesgos no estan alineados")
        if abs(dem_src.transform.b) > 1e-12 or abs(dem_src.transform.d) > 1e-12:
            raise HTTPException(status_code=500, detail="Raster rotado no admitido")

        rows, cols = dem_src.shape
        coords = [(request.start_row, request.start_col),
                  (request.goal_row, request.goal_col)]
        if any(not (0 <= r < rows and 0 <= c < cols) for r, c in coords):
            raise HTTPException(status_code=422, detail="Punto fuera de la extension del DEM")

        dem = dem_src.read(1, masked=True).filled(np.nan).astype(np.float32)
        risk = risk_src.read(1)
        xres, yres = map(abs, dem_src.res)

    try:
        result = calculate_route(
            risk=risk, dem=dem,
            start=(request.start_row, request.start_col),
            goal=(request.goal_row, request.goal_col),
            xres_m=xres, yres_m=yres,
            profile=request.profile,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    path = result.path
    elevations = np.array([float(dem[r, c]) for r, c in path], dtype=np.float64)
    cumulative = np.zeros(len(path), dtype=np.float64)
    segment_slopes = np.zeros(len(path), dtype=np.float64)
    for i in range(1, len(path)):
        r0, c0 = path[i - 1]
        r1, c1 = path[i]
        distance = hypot((c1 - c0) * xres, (r1 - r0) * yres)
        cumulative[i] = cumulative[i-1] + distance
        segment_slopes[i] = degrees(atan2(abs(elevations[i] - elevations[i-1]), distance))

    # Limitar puntos devueltos para que el grafico sea ligero, preservando inicio y fin.
    indices = np.unique(np.linspace(0, len(path)-1, min(len(path), 650), dtype=int))
    samples = [
        {
            "distance_m": round(float(cumulative[i]), 3),
            "elevation_m": round(float(elevations[i]), 3),
            "row": int(path[i][0]),
            "col": int(path[i][1]),
        }
        for i in indices
    ]

    return {
        "profile": request.profile,
        "start": list(result.start),
        "goal": list(result.goal),
        "stats": {
            "distance_m": round(float(cumulative[-1]), 3),
            "ascent_m": round(float(result.ascent_m), 3),
            "descent_m": round(float(result.descent_m), 3),
            "start_elevation_m": round(float(elevations[0]), 3),
            "end_elevation_m": round(float(elevations[-1]), 3),
            "min_elevation_m": round(float(elevations.min()), 3),
            "max_elevation_m": round(float(elevations.max()), 3),
            "net_elevation_change_m": round(float(elevations[-1] - elevations[0]), 3),
            "max_segment_slope_deg": round(float(segment_slopes.max()), 3),
        },
        "samples": samples,
        "note": "Perfil experimental calculado del DEM sin suavizar. Los maximos locales pueden incluir ruido fotogrametrico. No apto para EVA real."
    }

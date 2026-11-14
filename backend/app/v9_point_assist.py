"""Optional V9 assisted waypoint selection. Never silently moves a requested point."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from math import hypot
import numpy as np
from backend.app.v9_api import data

router = APIRouter(prefix="/v9", tags=["V9 assisted waypoints"])

class NearestRequest(BaseModel):
    row: int
    col: int
    radius_cells: int = Field(default=8, ge=1, le=20)

LABELS = {0: "sin datos", 1: "baja (0-5 grados)", 2: "moderada (5-10 grados)",
          3: "alta (10-15 grados)", 4: "restringida (>15 grados)"}

@router.post("/point/nearest")
def nearest_point(req: NearestRequest):
    d = data()
    h, w = d['rows'], d['cols']
    if not (0 <= req.row < h and 0 <= req.col < w):
        raise HTTPException(status_code=422, detail="Punto fuera de la cuadricula CTX")
    risk = d['risk']
    dem = d['dem']
    cls = int(risk[req.row, req.col])
    orig = {"row": req.row, "col": req.col}
    valid = cls in (1, 2, 3) and bool(np.isfinite(dem[req.row, req.col]))
    if valid:
        return {"original": orig, "original_valid": True, "reason": "celda permitida", "proposal": None}
    reason = "elevacion no disponible" if not np.isfinite(dem[req.row, req.col]) or cls == 0 else LABELS.get(cls, "categoria desconocida")
    best = None
    # Search within metric circle. Prefer proximity first, then lower risk.
    for dr in range(-req.radius_cells, req.radius_cells + 1):
        r = req.row + dr
        if not 0 <= r < h: continue
        for dc in range(-req.radius_cells, req.radius_cells + 1):
            c = req.col + dc
            if not 0 <= c < w: continue
            code = int(risk[r, c])
            if code not in (1, 2, 3) or not np.isfinite(dem[r, c]): continue
            distance = hypot(dr * d['yres'], dc * d['xres'])
            if distance > req.radius_cells * max(d['xres'], d['yres']): continue
            # Stable deterministic tie-break; nearest first.
            key = (distance, code, r, c)
            if best is None or key < best[0]: best = (key, r, c, code, distance)
    proposal = None
    if best is not None:
        _, r, c, code, distance = best
        proposal = {"row": r, "col": c, "distance_m": round(distance, 2),
                    "risk_class": code, "risk_label": LABELS[code]}
    return {"original": orig, "original_valid": False, "reason": reason,
            "proposal": proposal, "search_radius_m": round(req.radius_cells * max(d['xres'], d['yres']), 1),
            "warning": "Propuesta en grilla CTX ~100 m; debe confirmarla el usuario y no es transitabilidad certificada"}

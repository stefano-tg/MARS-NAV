"""Experimental, non-operational models. All lengths are horizontal unless noted."""

import itertools
import json
from dataclasses import asdict, dataclass
from functools import lru_cache
from hashlib import sha256
from math import atan, degrees, hypot, radians, tan
from pathlib import Path

import numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_origin

from .engine import AEB_K, ASCENT_PARAMS, DESCENT_K, PROFILES


@dataclass(frozen=True)
class Vehicle:
    mass_kg: float
    max_angle_deg: float
    speed_m_min: float
    crr: float | None
    aux_kw: float
    efficiency: float | None = 0.65

    @property
    def grade_limit(self):
        return tan(radians(self.max_angle_deg))


# Scenario inputs, NOT measured rover parameters. EVA has no wheel drive.
VEHICLES = {
    "science": Vehicle(1025, 12, 35, 0.08, 0.11),
    "scout": Vehicle(180, 10, 50, 0.07, 0.06),
    "cargo": Vehicle(1600, 8, 22, 0.09, 0.14),
    "eva": Vehicle(180, 8, 35, None, 0.25, None),
}
G_MARS = 3.721  # m/s², modelling assumption


def resources(vehicle, distance, ascent, equipment_kg, stop_min, instrument_kw):
    """Electrical budget in kWh. No regenerative braking or metabolic model."""
    v = VEHICLES[vehicle]
    mass = v.mass_kg + equipment_kg
    drive = None
    potential_j = mass * G_MARS * ascent
    rolling_j = None
    if v.crr is not None:
        rolling_j = mass * G_MARS * v.crr * distance
        drive = (rolling_j + potential_j) / (v.efficiency * 3.6e6)
    travel = distance / v.speed_m_min
    aux = v.aux_kw * (travel + stop_min) / 60
    science = instrument_kw * stop_min / 60
    return {
        "vehicle": vehicle,
        "parameters": asdict(v),
        "total_mass_kg": mass,
        "g_m_s2": G_MARS,
        "max_abs_grade": v.grade_limit,
        "instrument_kw": instrument_kw,
        "equipment_kg": equipment_kg,
        "travel_min": travel,
        "science_min": stop_min,
        "potential_j": potential_j,
        "rolling_j": rolling_j,
        "drive_kwh": drive,
        "aux_kwh": aux,
        "instrument_kwh": science,
        "electric_kwh": (drive or 0.0) + aux + science,
        "scope": "auxiliary_and_instruments_only"
        if drive is None
        else "conceptual_rover",
    }


@dataclass(frozen=True)
class Geology:
    labels: tuple[str, ...]
    ids: np.ndarray
    aeb: np.ndarray


@lru_cache(maxsize=1)
def geology():
    """Only the vetted V9 export. Coordinates are local pixel edges, y up."""
    path = (
        Path(__file__).resolve().parents[3]
        / "frontend/public/maps/jezero_geology_ctx_v9.geojson"
    )
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if (
        sha256(raw).hexdigest()
        != "306f77235b23230a0fa97d9a736cf5fe1c805abedc4474b727d7aab7ccaf87e1"
    ):
        raise ValueError("Unverified SIM 3464 pixel export")
    doc = json.loads(raw)
    if doc["properties"]["coordinate_system"] != "MARS-PIXEL":
        raise ValueError("Expected V9 pixel coordinates")
    features = [(f["geometry"], f["properties"]["symbol"]) for f in doc["features"]]
    labels = ("", *sorted({code for _, code in features}))
    opts = {
        "out_shape": (1014, 892),
        "transform": from_origin(0, 1014, 1, 1),
        "fill": 0,
        "dtype": "uint8",
        "skip_invalid": False,
    }
    ids = rasterize([(g, labels.index(code)) for g, code in features], **opts)
    aeb = rasterize(
        [(g, 1) for g, code in features if code == "Aeb"], all_touched=True, **opts
    ).astype(bool)
    return Geology(labels, ids, aeb)


def diagnostics(path, grid, geo=None):
    """Full route. Distance-weighted P95 of absolute directional angles."""
    z = grid["dem"]
    angles, lengths = [], []
    mapped = touched = 0.0
    units = set()
    for a, b in itertools.pairwise(path):
        length = hypot((a[0] - b[0]) * grid["yres"], (a[1] - b[1]) * grid["xres"])
        lengths.append(length)
        angles.append(degrees(atan(abs(float(z[b]) - float(z[a])) / length)))
        if geo is not None:
            for cell in (a, b):
                uid = int(geo.ids[cell])
                if uid:
                    mapped += length / 2
                    units.add(geo.labels[uid])
                if geo.aeb[cell]:
                    touched += length / 2
    distance = sum(lengths)
    peak = p95 = None
    if distance:
        peak = max(angles)
        order = np.argsort(angles)
        cumulative = np.cumsum(np.asarray(lengths)[order])
        p95 = angles[order[np.searchsorted(cumulative, distance * 0.95)]]
    result = {"max_abs_angle_deg": peak, "p95_abs_angle_deg": p95, "geology": None}
    if geo is not None:
        result["geology"] = {
            "units": sorted(units),
            "unique_geologic_units": len(units),
            "center_mapped_pct": min(100.0, 100 * mapped / distance)
            if distance
            else None,
            "aeb_touched_pct": min(100.0, 100 * touched / distance)
            if distance
            else None,
        }
    return result


def cost_parameters(profile, penalize_aeb):
    k, power = ASCENT_PARAMS["grade_guide"].get(profile, (0.0, 1.0))
    return {
        "model": "scientific",
        "k_up": k,
        "k_down": DESCENT_K[profile],
        "power": power,
        "k_aeb": AEB_K[profile] if penalize_aeb else 0.0,
        "class_weights": PROFILES[profile],
        "exposure": "half_each_endpoint",
    }

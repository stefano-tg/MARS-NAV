
"""
MARS NAV - MOTOR DE NAVEGACION MARCIANA V2.1
NASA Space Apps Challenge 2026

Funciones:
- Planificacion de rutas mediante A*
- Tres perfiles: corta, equilibrada, conservadora
- Bloqueo de pendientes restringidas
- Prevencion de movimiento diagonal por esquinas bloqueadas
- Calculo de distancias, ascensos y descensos
- Estadisticas de riesgo ponderadas por distancia
- Comparacion de rutas compatible con FastAPI

IMPORTANTE:
Modelo experimental basado en pendientes.
No certificado para navegacion EVA real.
"""

from __future__ import annotations

from dataclasses import dataclass
from heapq import heappop, heappush
from math import hypot, isfinite
from time import perf_counter
from typing import Callable, Literal, Mapping

import numpy as np


# ==========================================
# CONFIGURACION GENERAL
# ==========================================

Cell = tuple[int, int]
CostModel = Literal["v9", "grade_matched", "grade_guide", "grade_down", "scientific"]

# C1 only. Keep destination weights and leave descent unpenalized.
# Matched control: 100 m / 5 m reproduces V9 at exactly 100 m.
# Guide hypotheses (pp. 4–5), not measured vehicle parameters.
# Each pair is (dimensionless ascent coefficient, exponent).
ASCENT_PARAMS = {
    "grade_matched": {"equilibrada": (20.0, 1.0), "conservadora": (20.0, 1.0)},
    "grade_guide": {"equilibrada": (6.0, 1.0), "conservadora": (10.0, 1.2)},
}

# k_down and k_Aeb are sensitivity assumptions, not measured traction.
DESCENT_K = {"corta": 0.0, "equilibrada": 2.5, "conservadora": 4.0}
AEB_K = {"corta": 0.0, "equilibrada": 0.8, "conservadora": 1.8}

NEIGHBORS: tuple[Cell, ...] = (
    (-1, 0),
    (1, 0),
    (0, -1),
    (0, 1),
    (-1, -1),
    (-1, 1),
    (1, -1),
    (1, 1),
)

# Categorias:
# 0 = Sin datos
# 1 = Pendiente baja
# 2 = Pendiente moderada
# 3 = Pendiente alta
# 4 = Pendiente restringida

# Las categorias 0 y 4 estan bloqueadas.

PROFILES: dict[str, dict[int, float]] = {
    "corta": {
        1: 1.0,
        2: 1.0,
        3: 1.0,
    },
    "equilibrada": {
        1: 1.0,
        2: 2.0,
        3: 5.0,
    },
    "conservadora": {
        1: 1.0,
        2: 3.0,
        3: 8.0,
    },
}


# ==========================================
# ESTRUCTURA DE RESULTADOS
# ==========================================

@dataclass
class RouteResult:
    profile: str
    start: Cell
    goal: Cell
    path: list[Cell]

    distance_m: float
    ascent_m: float
    descent_m: float
    total_cost: float

    distance_by_risk_m: dict[int, float]
    expanded_nodes: int = 0
    runtime_ms: float = 0.0

    @property
    def risk_percent(self) -> dict[int, float]:
        """Porcentaje de distancia por categoria."""

        if self.distance_m == 0:
            return {
                1: 0.0,
                2: 0.0,
                3: 0.0,
            }

        return {
            category: (
                100.0
                * self.distance_by_risk_m[category]
                / self.distance_m
            )
            for category in (1, 2, 3)
        }


# ==========================================
# ALGORITMO A*
# ==========================================

def calculate_route(
    risk: np.ndarray,
    dem: np.ndarray,
    start: Cell,
    goal: Cell,
    xres_m: float,
    yres_m: float,
    profile: str = "equilibrada",
    *,
    cost_model: CostModel = "v9",
    max_abs_grade: float | None = None,
    aeb_mask: np.ndarray | None = None,
    step_filter: Callable[[int, int, int, int], bool] | None = None,
) -> RouteResult:

    """
    Calcula una ruta mediante A*.

    Parametros:
        risk: Raster de categorias de riesgo.
        dem: Modelo digital de elevacion.
        start: (fila, columna).
        goal: (fila, columna).
        xres_m: Resolucion horizontal en metros.
        yres_m: Resolucion vertical en metros.
        profile: Perfil de optimizacion.
        cost_model: v9 por defecto. Los modelos grade_* aplican
            1 + k * max(0, dz / distancia_horizontal)**p al ascenso.
            grade_down añade descenso y scientific simetriza pesos y
            exposiciones. Corta siempre minimiza distancia horizontal.
        max_abs_grade: límite opcional de |dz/d|, razón en m/m.
        aeb_mask: máscara booleana opcional, solo para scientific.
        step_filter: veto experimental adicional (fila, columna, fila destino,
            columna destino). Debe ser determinista y depender solo del paso.

    Retorna:
        RouteResult

    Requiere un raster proyectado en metros,
    con pixeles sin rotacion.
    """

    # --------------------------------------
    # VALIDACIONES
    # --------------------------------------

    started = perf_counter()
    if (
        risk.ndim != 2
        or dem.ndim != 2
        or risk.shape != dem.shape
    ):
        raise ValueError(
            "DEM y mapa de riesgos deben "
            "ser matrices 2D de igual dimension."
        )

    if profile not in PROFILES:
        raise ValueError(
            f"Perfil desconocido: {profile}"
        )

    symmetric = cost_model == "scientific"
    if step_filter is not None and not symmetric:
        raise ValueError("Extra step filters require the scientific model")
    with_descent = cost_model in ("grade_down", "scientific")
    if max_abs_grade is not None and (
        not isfinite(max_abs_grade) or max_abs_grade < 0
    ):
        raise ValueError("Expected a non-negative, finite grade limit")
    if aeb_mask is not None and (
        not symmetric or aeb_mask.shape != risk.shape or aeb_mask.dtype != np.bool_
    ):
        raise ValueError("Aeb requires scientific and a matching boolean grid")
    if not with_descent and cost_model != "v9" and cost_model not in ASCENT_PARAMS:
        raise ValueError(f"Modelo de coste desconocido: {cost_model}")

    ascent_params = None
    if cost_model != "v9" and profile != "corta":
        ascent_params = ASCENT_PARAMS["grade_guide" if with_descent else cost_model][profile]
    k_down = DESCENT_K[profile] if with_descent else 0.0
    expanded = 0

    if not all(
        isfinite(value) and value > 0
        for value in (xres_m, yres_m)
    ):
        raise ValueError(
            "La resolucion debe ser positiva."
        )

    rows, cols = risk.shape

    weights: Mapping[int, float] = PROFILES[profile]

    # --------------------------------------
    # VALIDAR CELDAS TRANSITABLES
    # --------------------------------------

    def valid(r: int, c: int) -> bool:

        return (
            0 <= r < rows
            and 0 <= c < cols
            and int(risk[r, c]) in weights
            and bool(np.isfinite(dem[r, c]))
        )

    sr, sc = start
    gr, gc = goal

    if not valid(sr, sc):
        raise ValueError(
            f"Inicio fuera de cobertura "
            f"o bloqueado: {start}"
        )

    if not valid(gr, gc):
        raise ValueError(
            f"Destino fuera de cobertura "
            f"o bloqueado: {goal}"
        )

    # --------------------------------------
    # INICIO IGUAL A DESTINO
    # --------------------------------------

    if start == goal:
        return RouteResult(
            profile=profile,
            start=start,
            goal=goal,
            path=[start],
            runtime_ms=(perf_counter() - started) * 1000,
            distance_m=0.0,
            ascent_m=0.0,
            descent_m=0.0,
            total_cost=0.0,
            distance_by_risk_m={
                1: 0.0,
                2: 0.0,
                3: 0.0,
            },
        )

    # --------------------------------------
    # HEURISTICA EUCLIDIANA
    # --------------------------------------

    def heuristic(r: int, c: int) -> float:

        return hypot(
            (gr - r) * yres_m,
            (gc - c) * xres_m,
        )

    # --------------------------------------
    # MEMORIA DE BUSQUEDA
    # --------------------------------------

    costs = np.full(
        (rows, cols),
        np.inf,
        dtype=np.float64,
    )

    parent = np.full(
        (rows, cols),
        -1,
        dtype=np.int32,
    )

    closed = np.zeros(
        (rows, cols),
        dtype=np.bool_,
    )

    costs[sr, sc] = 0.0

    heap = []

    heappush(
        heap,
        (
            heuristic(sr, sc),
            0.0,
            sr,
            sc,
        ),
    )

    # ======================================
    # BUSQUEDA A*
    # ======================================

    while heap:

        _, current_cost, r, c = heappop(heap)

        if closed[r, c]:
            continue

        if current_cost > costs[r, c] + 1e-9:
            continue

        if (r, c) == goal:
            break

        closed[r, c] = True
        expanded += 1

        # ----------------------------------
        # EXPLORAR VECINOS
        # ----------------------------------

        for dr, dc in NEIGHBORS:

            nr = r + dr
            nc = c + dc

            if not valid(nr, nc):
                continue

            if closed[nr, nc]:
                continue

            # ----------------------------------
            # EVITAR ESQUINAS BLOQUEADAS
            # ----------------------------------

            if dr != 0 and dc != 0:

                if (
                    not valid(r + dr, c)
                    or not valid(r, c + dc)
                ):
                    continue

            # ----------------------------------
            # DISTANCIA DEL MOVIMIENTO
            # ----------------------------------

            distance = hypot(
                dc * xres_m,
                dr * yres_m,
            )

            # ----------------------------------
            # CAMBIO DE ELEVACION
            # ----------------------------------

            dz = (
                float(dem[nr, nc])
                - float(dem[r, c])
            )

            # ----------------------------------
            # COSTO SEGUN PERFIL
            # ----------------------------------

            if max_abs_grade is not None and abs(dz) > max_abs_grade * distance:
                continue

            if step_filter is not None and not step_filter(r, c, nr, nc):
                continue

            if profile == "corta":

                # Minimiza distancia horizontal
                # sin penalizaciones adicionales.

                step_cost = distance

            else:

                risk_weight = weights[
                    int(risk[nr, nc])
                ]

                if symmetric:
                    risk_weight = (weights[int(risk[r, c])] + risk_weight) / 2
                if ascent_params is None:
                    ascent_factor = 1.0 + max(0.0, dz) / 5.0
                else:
                    k_up, power = ascent_params
                    grade = dz / distance
                    ascent_factor = (1.0 + k_up * max(0.0, grade) ** power
                                     + k_down * max(0.0, -grade) ** power)
                if aeb_mask is not None and (aeb_mask[r, c] or aeb_mask[nr, nc]):
                    risk_weight *= 1 + AEB_K[profile]

                step_cost = (
                    distance
                    * risk_weight
                    * ascent_factor
                )

            new_cost = (
                current_cost + step_cost
            )

            # ----------------------------------
            # ACTUALIZAR MEJOR CAMINO
            # ----------------------------------

            if new_cost + 1e-9 < costs[nr, nc]:

                costs[nr, nc] = new_cost

                parent[nr, nc] = (
                    r * cols + c
                )

                priority = (
                    new_cost
                    + heuristic(nr, nc)
                )

                heappush(
                    heap,
                    (
                        priority,
                        new_cost,
                        nr,
                        nc,
                    ),
                )

    # ======================================
    # VERIFICAR EXISTENCIA DE RUTA
    # ======================================

    if not np.isfinite(costs[gr, gc]):
        raise RuntimeError(
            "No existe una ruta transitable "
            "entre inicio y destino."
        )

    # ======================================
    # RECONSTRUIR TRAYECTORIA
    # ======================================

    path: list[Cell] = []

    r, c = goal

    while (r, c) != start:

        path.append((r, c))

        previous = int(parent[r, c])

        if previous < 0:
            raise RuntimeError(
                "Error reconstruyendo ruta."
            )

        r, c = divmod(previous, cols)

    path.append(start)

    path.reverse()

    # ======================================
    # CALCULAR ESTADISTICAS
    # ======================================

    distance_m = 0.0
    ascent_m = 0.0
    descent_m = 0.0

    distance_by_risk = {
        1: 0.0,
        2: 0.0,
        3: 0.0,
    }

    for a, b in zip(path, path[1:]):

        r0, c0 = a
        r1, c1 = b

        segment_distance = hypot(
            (r1 - r0) * yres_m,
            (c1 - c0) * xres_m,
        )

        distance_m += segment_distance

        dz = (
            float(dem[r1, c1])
            - float(dem[r0, c0])
        )

        ascent_m += max(dz, 0.0)
        descent_m += max(-dz, 0.0)

        category = int(risk[r1, c1])

        if symmetric:
            distance_by_risk[int(risk[r0, c0])] += segment_distance / 2
            distance_by_risk[category] += segment_distance / 2
        else:
            distance_by_risk[category] += segment_distance

    # ======================================
    # DEVOLVER RESULTADO
    # ======================================

    return RouteResult(
        profile=profile,
        start=start,
        goal=goal,
        path=path,
        distance_m=distance_m,
        ascent_m=ascent_m,
        descent_m=descent_m,
        total_cost=float(costs[gr, gc]),
        distance_by_risk_m=distance_by_risk,
        expanded_nodes=expanded,
        runtime_ms=(perf_counter() - started) * 1000,
    )


# ==========================================
# COMPARACION DE LOS TRES PERFILES
# ==========================================

def compare_profiles(
    risk: np.ndarray,
    dem: np.ndarray,
    start: Cell,
    goal: Cell,
    pixel_size: float | None = None,
    xres_m: float | None = None,
    yres_m: float | None = None,
    *,
    cost_model: CostModel = "v9",
    max_abs_grade: float | None = None,
    aeb_mask: np.ndarray | None = None,
) -> dict:

    """
    Calcula los tres perfiles de MARS NAV.

    Compatible con la API FastAPI y con
    scripts independientes.

    pixel_size permite usar una resolucion
    cuadrada. Para pixeles rectangulares,
    proporcionar xres_m e yres_m.
    cost_model selecciona el mismo experimento para los tres perfiles.
    """

    if pixel_size is not None:
        if xres_m is None:
            xres_m = pixel_size
        if yres_m is None:
            yres_m = pixel_size

    if xres_m is None or yres_m is None:
        raise ValueError(
            "Debes proporcionar pixel_size "
            "o xres_m e yres_m."
        )

    results = {}

    for profile_name in PROFILES:

        result = calculate_route(
            risk=risk,
            dem=dem,
            start=start,
            goal=goal,
            xres_m=xres_m,
            yres_m=yres_m,
            profile=profile_name,
            cost_model=cost_model,
            max_abs_grade=max_abs_grade,
            aeb_mask=aeb_mask,
        )

        stats = {
            "distance_m": result.distance_m,
            "distance_km": result.distance_m / 1000.0,
            "ascent_m": result.ascent_m,
            "descent_m": result.descent_m,
            "total_cost": result.total_cost,
            "cells": len(result.path),
            "risk_percent": result.risk_percent,
            "distance_by_risk_m": result.distance_by_risk_m,
        }

        results[profile_name] = {
            "stats": stats,
            "start_used": result.start,
            "goal_used": result.goal,
            "path": result.path,
        }

    return results

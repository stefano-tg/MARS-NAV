from pathlib import Path
import heapq
import math

import numpy as np
import rasterio
import matplotlib.pyplot as plt

BASE = Path(__file__).resolve().parents[1]
DATA = BASE / "data" / "processed"

RISK_FILE = DATA / "jezero_risk_map.tif"
DEM_FILE = DATA / "jezero_dem_2km.tif"
OUTPUT_IMG = DATA / "jezero_route_demo.png"

# -----------------------------------------
# CONFIGURACION INICIAL
# -----------------------------------------
# Coordenadas en formato (fila, columna)
# Puedes cambiarlas luego si quieres
START = (1700, 180)
GOAL  = (250, 1700)

# Costos por categoria de riesgo
# 1 = baja, 2 = moderada, 3 = alta, 4 = restringida
RISK_COST = {
    1: 1.0,
    2: 2.5,
    3: 6.0,
    4: None,   # bloqueada
}

# 8 vecinos
NEIGHBORS = [
    (-1,  0), (1,  0), (0, -1), (0,  1),
    (-1, -1), (-1, 1), (1, -1), (1,  1)
]


def in_bounds(r, c, rows, cols):
    return 0 <= r < rows and 0 <= c < cols


def heuristic(a, b, pixel_size):
    dr = a[0] - b[0]
    dc = a[1] - b[1]
    return math.hypot(dr, dc) * pixel_size


def step_distance(a, b, pixel_size):
    dr = abs(a[0] - b[0])
    dc = abs(a[1] - b[1])
    return math.hypot(dr, dc) * pixel_size


def reconstruct_path(came_from, current):
    path = [current]
    while current in came_from:
        current = came_from[current]
        path.append(current)
    path.reverse()
    return path


def find_nearest_valid(cell, risk):
    rows, cols = risk.shape
    r0, c0 = cell

    if in_bounds(r0, c0, rows, cols):
        val = int(risk[r0, c0])
        if val in RISK_COST and RISK_COST[val] is not None:
            return (r0, c0)

    max_radius = max(rows, cols)
    for radius in range(1, max_radius):
        for dr in range(-radius, radius + 1):
            for dc in range(-radius, radius + 1):
                r = r0 + dr
                c = c0 + dc
                if not in_bounds(r, c, rows, cols):
                    continue
                val = int(risk[r, c])
                if val in RISK_COST and RISK_COST[val] is not None:
                    return (r, c)

    raise RuntimeError("No se encontro una celda transitable cercana.")


def astar(risk, dem, start, goal, pixel_size):
    rows, cols = risk.shape

    start = find_nearest_valid(start, risk)
    goal = find_nearest_valid(goal, risk)

    open_heap = []
    heapq.heappush(open_heap, (0, start))

    came_from = {}
    g_score = {start: 0.0}
    f_score = {start: heuristic(start, goal, pixel_size)}

    visited = set()

    while open_heap:
        _, current = heapq.heappop(open_heap)

        if current in visited:
            continue
        visited.add(current)

        if current == goal:
            return reconstruct_path(came_from, current), start, goal

        cr, cc = current

        for dr, dc in NEIGHBORS:
            nr, nc = cr + dr, cc + dc

            if not in_bounds(nr, nc, rows, cols):
                continue

            category = int(risk[nr, nc])

            if category not in RISK_COST:
                continue

            category_cost = RISK_COST[category]

            if category_cost is None:
                continue

            neighbor = (nr, nc)

            base_dist = step_distance(current, neighbor, pixel_size)

            # Penalizacion por categoria
            risk_penalty = category_cost

            # Penalizacion suave por cambio de elevacion
            dz = float(dem[nr, nc] - dem[cr, cc])
            elevation_penalty = 1.0 + max(0.0, dz) / 5.0

            move_cost = base_dist * risk_penalty * elevation_penalty

            tentative_g = g_score[current] + move_cost

            if tentative_g < g_score.get(neighbor, float("inf")):
                came_from[neighbor] = current
                g_score[neighbor] = tentative_g
                f = tentative_g + heuristic(neighbor, goal, pixel_size)
                f_score[neighbor] = f
                heapq.heappush(open_heap, (f, neighbor))

    raise RuntimeError("No se encontro una ruta entre inicio y destino.")


def compute_route_stats(path, dem, risk, pixel_size):
    total_distance = 0.0
    total_uphill = 0.0
    categories = []

    for i in range(1, len(path)):
        a = path[i - 1]
        b = path[i]

        total_distance += step_distance(a, b, pixel_size)

        dz = float(dem[b] - dem[a])
        if dz > 0:
            total_uphill += dz

    for r, c in path:
        categories.append(int(risk[r, c]))

    categories = np.array(categories)

    stats = {
        "distance_m": total_distance,
        "distance_km": total_distance / 1000.0,
        "uphill_m": total_uphill,
        "cells": len(path),
        "pct_low": float(np.mean(categories == 1) * 100),
        "pct_moderate": float(np.mean(categories == 2) * 100),
        "pct_high": float(np.mean(categories == 3) * 100),
    }

    return stats


def main():
    with rasterio.open(RISK_FILE) as risk_src, rasterio.open(DEM_FILE) as dem_src:
        risk = risk_src.read(1)
        dem = dem_src.read(1).astype(np.float32)

        nodata_dem = dem_src.nodata
        if nodata_dem is not None:
            dem = np.where(dem == nodata_dem, np.nan, dem)

        pixel_size = abs(dem_src.res[0])

        path, start_fixed, goal_fixed = astar(
            risk=risk,
            dem=dem,
            start=START,
            goal=GOAL,
            pixel_size=pixel_size
        )

        stats = compute_route_stats(path, dem, risk, pixel_size)

        # ---------------------------------
        # VISUALIZACION
        # ---------------------------------
        color_map = np.zeros((risk.shape[0], risk.shape[1], 3), dtype=np.float32)

        # baja
        color_map[risk == 1] = [0.16, 0.55, 0.35]
        # moderada
        color_map[risk == 2] = [0.89, 0.75, 0.28]
        # alta
        color_map[risk == 3] = [0.91, 0.54, 0.20]
        # restringida
        color_map[risk == 4] = [0.78, 0.25, 0.25]

        fig, ax = plt.subplots(figsize=(10, 10))
        ax.imshow(color_map, interpolation="nearest")

        pr = [p[0] for p in path]
        pc = [p[1] for p in path]

        ax.plot(pc, pr, linewidth=2.5)

        ax.scatter(start_fixed[1], start_fixed[0], s=80, marker="o", label="Inicio")
        ax.scatter(goal_fixed[1], goal_fixed[0], s=80, marker="X", label="Destino")

        ax.set_title("MARS NAV - Ruta A* sobre mapa de riesgos")
        ax.set_xlabel("Columna del raster")
        ax.set_ylabel("Fila del raster")
        ax.legend(loc="upper left")

        plt.tight_layout()
        plt.savefig(OUTPUT_IMG, dpi=180)
        plt.close()

        print("\nMARS NAV - PLANIFICACION DE RUTA")
        print("-" * 45)
        print("Inicio solicitado:", START)
        print("Inicio utilizado:", start_fixed)
        print("Destino solicitado:", GOAL)
        print("Destino utilizado:", goal_fixed)
        print("Longitud de ruta:", stats["cells"], "celdas")
        print("Distancia total:", round(stats["distance_m"], 2), "m")
        print("Distancia total:", round(stats["distance_km"], 3), "km")
        print("Ascenso acumulado:", round(stats["uphill_m"], 2), "m")
        print("Trayecto en riesgo bajo:", round(stats["pct_low"], 2), "%")
        print("Trayecto en riesgo moderado:", round(stats["pct_moderate"], 2), "%")
        print("Trayecto en riesgo alto:", round(stats["pct_high"], 2), "%")
        print("\nARCHIVO GENERADO")
        print(OUTPUT_IMG)


if __name__ == "__main__":
    main()
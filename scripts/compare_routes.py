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
OUTPUT_IMG = DATA / "jezero_routes_comparison.png"

START = (1700, 180)
GOAL  = (250, 1700)

NEIGHBORS = [
    (-1,  0), (1,  0), (0, -1), (0,  1),
    (-1, -1), (-1, 1), (1, -1), (1,  1)
]

PROFILES = {
    "Ruta mas corta": {
        1: 1.0,
        2: 1.15,
        3: 1.35,
        4: None,
    },
    "Ruta mas segura": {
        1: 1.0,
        2: 3.0,
        3: 8.0,
        4: None,
    },
    "Ruta equilibrada": {
        1: 1.0,
        2: 2.0,
        3: 5.0,
        4: None,
    },
}

ROUTE_COLORS = {
    "Ruta mas corta": "cyan",
    "Ruta mas segura": "red",
    "Ruta equilibrada": "blue",
}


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


def find_nearest_valid(cell, risk, risk_cost):
    rows, cols = risk.shape
    r0, c0 = cell

    if in_bounds(r0, c0, rows, cols):
        val = int(risk[r0, c0])
        if val in risk_cost and risk_cost[val] is not None:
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
                if val in risk_cost and risk_cost[val] is not None:
                    return (r, c)

    raise RuntimeError("No se encontro una celda transitable cercana.")


def astar(risk, dem, start, goal, pixel_size, risk_cost):
    rows, cols = risk.shape

    start = find_nearest_valid(start, risk, risk_cost)
    goal = find_nearest_valid(goal, risk, risk_cost)

    open_heap = []
    heapq.heappush(open_heap, (0, start))

    came_from = {}
    g_score = {start: 0.0}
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

            if category not in risk_cost:
                continue

            category_cost = risk_cost[category]
            if category_cost is None:
                continue

                        
            # Evitar atravesar esquinas bloqueadas
            if dr != 0 and dc != 0:
                adjacent_1 = int(risk[cr + dr, cc])
                adjacent_2 = int(risk[cr, cc + dc])

                if (
                    risk_cost.get(adjacent_1) is None
                    or risk_cost.get(adjacent_2) is None
                ):
                    continue

            # Validar elevaciones
            if not (
                np.isfinite(dem[cr, cc])
                and np.isfinite(dem[nr, nc])
            ):
                continue

            neighbor = (nr, nc)
            base_dist = step_distance(
                current,
                neighbor,
                pixel_size
            )


            dz = float(dem[nr, nc] - dem[cr, cc])
            elevation_penalty = 1.0 + max(0.0, dz) / 5.0

            move_cost = base_dist * category_cost * elevation_penalty
            tentative_g = g_score[current] + move_cost

            if tentative_g < g_score.get(neighbor, float("inf")):
                came_from[neighbor] = current
                g_score[neighbor] = tentative_g
                f = tentative_g + heuristic(neighbor, goal, pixel_size)
                heapq.heappush(open_heap, (f, neighbor))

    raise RuntimeError("No se encontro una ruta.")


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

    return {
        "cells": len(path),
        "distance_m": total_distance,
        "distance_km": total_distance / 1000.0,
        "uphill_m": total_uphill,
        "pct_low": float(np.mean(categories == 1) * 100),
        "pct_moderate": float(np.mean(categories == 2) * 100),
        "pct_high": float(np.mean(categories == 3) * 100),
    }


def main():
    with rasterio.open(RISK_FILE) as risk_src, rasterio.open(DEM_FILE) as dem_src:
        risk = risk_src.read(1)
        dem = dem_src.read(1).astype(np.float32)

        nodata_dem = dem_src.nodata
        if nodata_dem is not None:
            dem = np.where(dem == nodata_dem, np.nan, dem)

        pixel_size = abs(dem_src.res[0])

        color_map = np.zeros((risk.shape[0], risk.shape[1], 3), dtype=np.float32)
        color_map[risk == 1] = [0.16, 0.55, 0.35]
        color_map[risk == 2] = [0.89, 0.75, 0.28]
        color_map[risk == 3] = [0.91, 0.54, 0.20]
        color_map[risk == 4] = [0.78, 0.25, 0.25]

        fig, ax = plt.subplots(figsize=(10, 10))
        ax.imshow(color_map, interpolation="nearest")

        all_results = {}

        used_start = None
        used_goal = None

        for name, risk_cost in PROFILES.items():
            path, start_fixed, goal_fixed = astar(
                risk=risk,
                dem=dem,
                start=START,
                goal=GOAL,
                pixel_size=pixel_size,
                risk_cost=risk_cost
            )

            stats = compute_route_stats(path, dem, risk, pixel_size)
            all_results[name] = stats

            pr = [p[0] for p in path]
            pc = [p[1] for p in path]

            ax.plot(pc, pr, linewidth=2.2, label=name, color=ROUTE_COLORS[name])

            used_start = start_fixed
            used_goal = goal_fixed

        ax.scatter(used_start[1], used_start[0], s=90, marker="o", label="Inicio", color="white")
        ax.scatter(used_goal[1], used_goal[0], s=90, marker="X", label="Destino", color="black")

        ax.set_title("MARS NAV - Comparacion de rutas A*")
        ax.set_xlabel("Columna del raster")
        ax.set_ylabel("Fila del raster")
        ax.legend(loc="upper left")

        plt.tight_layout()
        plt.savefig(OUTPUT_IMG, dpi=180)
        plt.close()

        print("\nMARS NAV - COMPARACION DE RUTAS")
        print("-" * 50)
        print("Inicio:", START)
        print("Destino:", GOAL)

        for name, stats in all_results.items():
            print("\n" + name)
            print("  Longitud:", stats["cells"], "celdas")
            print("  Distancia:", round(stats["distance_m"], 2), "m")
            print("  Distancia:", round(stats["distance_km"], 3), "km")
            print("  Ascenso acumulado:", round(stats["uphill_m"], 2), "m")
            print("  Riesgo bajo:", round(stats["pct_low"], 2), "%")
            print("  Riesgo moderado:", round(stats["pct_moderate"], 2), "%")
            print("  Riesgo alto:", round(stats["pct_high"], 2), "%")

        print("\nARCHIVO GENERADO")
        print(OUTPUT_IMG)


if __name__ == "__main__":
    main()
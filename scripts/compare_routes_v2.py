"""Comparacion de rutas A* a partir de los GeoTIFF locales."""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import BoundaryNorm, ListedColormap

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from backend.app.routing.engine import PROFILES, calculate_route  # noqa: E402

DATA = BASE / "data" / "processed"
START = (1700, 180)
GOAL = (250, 1700)


def main() -> None:
    with rasterio.open(DATA / "jezero_risk_map.tif") as risk_ds, rasterio.open(
        DATA / "jezero_dem_2km.tif"
    ) as dem_ds:
        if risk_ds.shape != dem_ds.shape or not risk_ds.transform.almost_equals(dem_ds.transform):
            raise ValueError("Los rasters no coinciden espacialmente")
        if risk_ds.crs != dem_ds.crs:
            raise ValueError("Los sistemas CRS no coinciden")
        if abs(dem_ds.transform.b) > 1e-9 or abs(dem_ds.transform.d) > 1e-9:
            raise ValueError("Se requiere un raster sin rotacion")
        if dem_ds.crs is None or not dem_ds.crs.is_projected:
            raise ValueError("Se requiere proyeccion local metrica")
        risk = risk_ds.read(1)
        dem = dem_ds.read(1, masked=True).filled(np.nan).astype(np.float32)
        xres, yres = (abs(dem_ds.res[0]), abs(dem_ds.res[1]))

    results = {}
    for profile in PROFILES:
        print(f"Calculando: {profile} ...", flush=True)
        results[profile] = calculate_route(risk, dem, START, GOAL, xres, yres, profile)

    cmap = ListedColormap(["#666666", "#278c58", "#e4c047", "#e98933", "#c64141"])
    norm = BoundaryNorm([-0.5, .5, 1.5, 2.5, 3.5, 4.5], cmap.N)
    fig, ax = plt.subplots(figsize=(10, 10))
    ax.imshow(risk, cmap=cmap, norm=norm, interpolation="nearest")
    colors = {"corta": "cyan", "equilibrada": "blue", "conservadora": "magenta"}
    for name, result in results.items():
        rr, cc = zip(*result.path)
        ax.plot(cc, rr, color=colors[name], linewidth=1.6, label=name.capitalize())
    ax.scatter([START[1]], [START[0]], color="white", edgecolor="black", s=75, label="Inicio", zorder=5)
    ax.scatter([GOAL[1]], [GOAL[0]], color="black", marker="X", s=75, label="Destino", zorder=5)
    ax.set_title("MARS NAV - Comparacion A* corregida")
    ax.set_xlabel("Columna del raster")
    ax.set_ylabel("Fila del raster")
    ax.legend(loc="upper left")
    fig.tight_layout()
    output = DATA / "jezero_routes_comparison_v2.png"
    fig.savefig(output, dpi=150)
    plt.close(fig)

    print("\nCOMPARACION DE RUTAS - METRICAS POR DISTANCIA")
    for name, result in results.items():
        print(f"\n{name.upper()}")
        print(f"  Distancia: {result.distance_m:.2f} m")
        print(f"  Ascenso: {result.ascent_m:.2f} m")
        print(f"  Descenso: {result.descent_m:.2f} m")
        print(f"  Coste optimizado: {result.total_cost:.2f}")
        for k in (1, 2, 3):
            print(f"  Riesgo {k}, distancia: {result.risk_percent[k]:.2f}%")
    print("\nImagen:", output)
    print("NOTA: Riesgos experimentales basados solo en pendientes; no apto para navegacion EVA real.")


if __name__ == "__main__":
    main()

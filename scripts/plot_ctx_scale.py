"""Create the C4 diagnostic figures from the archived numeric results."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from rasterio.transform import from_bounds

from scripts.ctx_scale import NATIVE, RAW, V9, centers, data, mission

INK, SUB, BLUE, GOLD, RED = "#112d40", "#415d6c", "#007395", "#ad6b00", "#c33a28"
SCALES = [
    (V9, "100 m · suavizado", BLUE),
    (RAW, "100 m · sin filtro", GOLD),
    (NATIVE, "20 m · nativo", RED),
]


def fmt(v, n=2):
    return f"{v:.{n}f}".replace(".", ",")


def text(fig, x, y, s, size=13, color=INK, bold=False):
    fig.text(x, y, s, fontsize=size, color=color, weight="bold" if bold else "normal")


def header(title, sub):
    fig = plt.figure(figsize=(16, 9), facecolor="white")
    text(
        fig,
        0.047,
        0.94,
        "MARS NAV     /     JEZERO      •      CTX     /     C4",
        13,
        BLUE,
        True,
    )
    text(fig, 0.047, 0.871, title, 25, INK, True)
    text(fig, 0.047, 0.822, sub, 14, SUB)
    return fig


def axis(fig, rect, title):
    ax = fig.add_axes(rect)
    ax.spines[:].set_visible(False)
    ax.set_facecolor("#f3f7f8")
    ax.grid(color="#d1dfe4", lw=0.7)
    ax.set_axisbelow(True)
    ax.tick_params(colors=SUB, labelsize=11)
    ax.set_title(title, loc="left", pad=13, weight="bold", fontsize=15, color=INK)
    return ax


def diagnostics(report, rows, path):
    sel = [p for p in rows if float(p[V9 + "_deg"]) > 15]
    total = len(rows)
    common = report["common_km2"]
    ns = report["points"]
    same = ns["comparisons"][V9 + "_to_" + NATIVE]
    fig = header(
        "El detalle del terreno cambia qué puntos superan los 15°",
        f"Superficie común de {fmt(common)} km² en Jezero. Se evaluaron las mismas {total} posiciones finales de Perseverance en las tres rejillas.",
    )
    left = axis(
        fig, [0.079, 0.36, 0.382, 0.37], "Distribución regional por intervalos de 1°"
    )
    for k, name, color in SCALES:
        v = report["region"][k]["common_area"]
        left.stairs(
            v["histogram_pct"][:25],
            np.arange(26),
            baseline=None,
            label=name,
            lw=2.5,
            color=color,
        )
    left.axvline(15, ls=":", color=INK, lw=1.6)
    left.set(
        xlim=(0, 25),
        ylim=(0, 19),
        xlabel="Pendiente del terreno (°)",
        ylabel="Área común por intervalo (%)",
    )
    left.legend(loc="upper right", framealpha=1, edgecolor="none", fontsize=11.5)
    right = axis(
        fig, [0.55, 0.36, 0.4, 0.37], f"Los {len(sel)} puntos restringidos de V9"
    )
    x = np.arange(len(sel))
    a, b = [np.array([float(p[k + "_deg"]) for p in sel]) for k in (V9, NATIVE)]
    right.vlines(x, np.minimum(a, b), np.maximum(a, b), colors="#809ba7", lw=1.35)
    right.scatter(x, a, label="V9", s=45, marker="s", color=BLUE, zorder=3)
    right.scatter(
        x,
        b,
        label="20 m",
        s=48,
        color=RED,
        edgecolors="white",
        linewidths=0.6,
        zorder=4,
    )
    right.axhline(15, color=INK, ls=":", lw=1.6)
    right.set(
        xlim=(-1, len(sel)),
        ylim=(11.8, 33),
        ylabel="Pendiente de la celda (°)",
        xlabel="Sol de la observación · puntos en orden temporal",
    )
    ticks = [0, 6, 10, 15, 20, 25, 31]
    right.set_xticks(ticks, [sel[i]["sol"] for i in ticks])
    right.set_yticks([15, 20, 25, 30])
    right.legend(loc="upper left", ncol=2, frameon=False)
    for i in np.flatnonzero(b <= 15):
        right.text(
            i, 12.35, sel[i]["sol"], ha="center", color=RED, weight="bold", size=10
        )
    for y, (k, name, color) in zip([0.244, 0.197, 0.15], SCALES, strict=True):
        v = report["region"][k]["common_area"]
        text(fig, 0.055, y, name, 12, color, True)
        text(fig, 0.223, y, "P95   " + fmt(v["p95_deg"]) + "°", 12)
        text(fig, 0.342, y, fmt(v["above_15_pct"]) + " % del área > 15°", 12)
    text(
        fig,
        0.53,
        0.244,
        f"{same['remain_restricted']} siguen restringidos y {same['leave']} dejan de estarlo.",
        15,
        INK,
        True,
    )
    text(
        fig,
        0.53,
        0.197,
        f"Otros {same['enter']} puntos superan el umbral a 20 m. Total de {ns['restricted'][NATIVE]} sobre {total}.",
        12.5,
    )
    text(
        fig,
        0.53,
        0.15,
        f"Los {len(sel)} puntos de V9 se agrupan en {ns['v9_restricted_distinct_cells']} celdas distintas.",
        12.5,
    )
    text(
        fig,
        0.047,
        0.082,
        "El histograma muestra hasta 25°. Los estadísticos incluyen toda la distribución. P95 es el percentil 95 de la pendiente.",
        11.5,
        INK,
        True,
    )
    text(
        fig,
        0.047,
        0.04,
        "USGS · Mars 2020 Science Investigation CTX DEM Mosaic    /    NASA-JPL · MMGIS, sol 2072    /    Cálculos de MARS NAV. Sin mediciones del chasis.",
        10.5,
        SUB,
    )
    fig.savefig(path, dpi=180)
    plt.close(fig)


def map_plans(report, folder, path):
    _, xy, parts = mission(folder)
    plans = report["replanned"]["mission"]
    fig = header(
        "El plan de 20 m se aleja más de la traza regional de Perseverance",
        "A* experimental equilibrado, límite de 12° y sin paradas intermedias. Cada rejilla usa los centros de celda de los mismos extremos JPL.",
    )
    ax = axis(
        fig,
        [0.061, 0.232, 0.572, 0.504],
        "Soles 13–2072   /   Coordenadas relativas al inicio",
    )

    def relative(z):
        return (z - xy[0]) / 1000

    ax.add_collection(
        LineCollection(
            [relative(p) for p in parts], colors=INK, linewidths=1.9, zorder=5
        )
    )
    handles = [Line2D([], [], color=INK, lw=2, label="NASA/JPL")]
    for (k, name, color), ls in zip(SCALES, ["-", "--", (0, (3, 1))], strict=True):
        h, w = report["region"][k]["shape"]
        grid = {"transform": from_bounds(*data()["bounds"], w, h)}
        line = relative(centers(plans[k]["path"], grid))
        (artist,) = ax.plot(*line.T, color=color, lw=2.4, ls=ls, label=name)
        handles.append(artist)
    for pos, label in [(xy[0], "Inicio"), (xy[-1], "Fin")]:
        p = relative(pos)
        ax.scatter(*p, facecolor="white", edgecolor=INK, s=70, lw=2, zorder=7)
        ax.annotate(
            label,
            p,
            xytext=(10, -5) if label == "Inicio" else (36, -15),
            arrowprops={"arrowstyle": "-", "color": INK} if label == "Fin" else None,
            textcoords="offset points",
            size=12,
            color=INK,
            weight="bold",
        )
    ax.set(
        xlim=(-13.7, 1.7),
        ylim=(-1.9, 4.75),
        aspect="equal",
        xlabel="Este relativo (km)",
        ylabel="Norte relativo (km)",
    )
    ax.legend(
        handles=handles,
        loc="lower center",
        bbox_to_anchor=(0.5, -0.314),
        frameon=False,
        ncol=4,
        fontsize=11,
    )
    text(fig, 0.663, 0.724, "Comparación de los planes", 16, INK, True)
    for y, (k, name, color) in zip([0.661, 0.509, 0.357], SCALES, strict=True):
        v = plans[k]
        text(
            fig,
            0.663,
            y,
            name + "   /   " + fmt(v["length_m"] / 1000, 3) + " km",
            14,
            color,
            True,
        )
        text(
            fig,
            0.663,
            y - 0.045,
            "Separación media   " + fmt(v["symmetric_mean_m"]) + " m",
            12,
        )
        text(
            fig,
            0.663,
            y - 0.086,
            "Traza JPL a ≤100 m   " + fmt(v["jpl_within_100_pct"]) + " %",
            12,
        )
    text(
        fig,
        0.663,
        0.19,
        "Traza JPL proyectada   "
        + fmt(report["fixed"]["mission"][V9]["length_m"] / 1000, 3)
        + " km",
        13,
        INK,
        True,
    )
    text(
        fig,
        0.047,
        0.082,
        "La separación es la media de las distancias en ambos sentidos. Las paradas científicas influyen en el recorrido observado.",
        11.5,
        INK,
        True,
    )
    text(
        fig,
        0.047,
        0.04,
        "USGS · CTX DEM de Jezero    /    NASA-JPL · MMGIS, sol 2072    /    MARS NAV · vecino más próximo sobre segmentos, muestreo máximo de 5 m.",
        10.5,
        SUB,
    )
    fig.savefig(path, dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("results", "nasa", "output"):
        p.add_argument(key, type=Path)
    a = p.parse_args()
    a.output.mkdir(exist_ok=True, parents=True)
    report = json.loads((a.results / "scale.json").read_bytes())
    with (a.results / "waypoints.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    diagnostics(report, rows, a.output / "MARS_NAV_C4_pendientes.png")
    map_plans(report, a.nasa, a.output / "MARS_NAV_C4_rutas.png")

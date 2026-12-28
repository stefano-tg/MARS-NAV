"""Plot the 48 paired C4 positions. Input is the CSV produced by ctx_direction."""

import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

INK = "#102e40"
SUB = "#436173"
COLORS = {"L": "#067a92", "T": "#bf501d", "LT": "#69409a", "within": "#19764a"}
NAMES = {
    "L": "Solo longitudinal",
    "T": "Solo transversal",
    "LT": "Ambas componentes",
    "within": "Ninguna componente",
}


def draw(file, output):
    with file.open(encoding="utf-8", newline="") as src:
        rows = list(csv.DictReader(src))
    pts = [p for p in rows if p["screen_20"] != "undefined"]
    long = np.array([abs(float(p["long_deg_20"])) for p in pts])
    cross = np.array([abs(float(p["left_deg_20"])) for p in pts])
    colors = [COLORS[p["screen_20"]] for p in pts]
    fig = plt.figure(figsize=(16, 9), facecolor="white")

    def text(x, y, s, size=13, color=INK, weight="normal"):
        fig.text(x, y, s, fontsize=size, color=color, weight=weight)

    text(
        0.045,
        0.948,
        "MARS NAV    /    JEZERO     •     CTX 20 m     /     DIRECCIÓN DE AVANCE",
        13,
        COLORS["L"],
        "bold",
    )
    text(
        0.045,
        0.879,
        "La pendiente lateral cambia la interpretación de la ruta",
        26,
        INK,
        "bold",
    )
    text(
        0.045,
        0.825,
        f"{len(rows)} posiciones de Perseverance en celdas de más de 15°. Se pudo estimar el rumbo de llegada en {len(pts)} de ellas.",
        15,
        SUB,
    )
    ax = fig.add_axes([0.08, 0.217, 0.492, 0.535])
    ax.set_facecolor("#f1f6f8")
    ax.spines[:].set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(color="#d7e3e8", lw=0.8)
    ax.fill_between([0, 12], 0, 12, color="#e4f2e8", zorder=0)
    t = np.linspace(0, 15, 240)
    q = np.degrees(
        np.arctan(
            np.sqrt(
                np.maximum(0, np.tan(np.radians(15)) ** 2 - np.tan(np.radians(t)) ** 2)
            )
        )
    )
    ax.plot(t, q, c="#728592", lw=1.5, ls=":")
    ax.axhline(12, ls="--", c=INK, lw=1.1)
    ax.axvline(12, ls="--", c=INK, lw=1.1)
    ax.set(
        xlim=(0, 33),
        ylim=(0, 20),
        xticks=np.arange(0, 34, 3),
        yticks=np.arange(0, 21, 4),
    )
    ax.set_aspect("equal")
    ax.set_xlabel("Pendiente longitudinal absoluta (°)", size=13, color=INK, labelpad=9)
    ax.set_ylabel("Pendiente transversal absoluta (°)", size=13, color=INK, labelpad=9)
    ax.tick_params(labelsize=11, colors=SUB)
    ax.scatter(long, cross, s=84, c=colors, edgecolors="white", lw=1.05, zorder=4)
    for sol, target in [(1478, (0.65, 18.1)), (1150, (3.6, 5.5))]:
        i = next(i for i, p in enumerate(pts) if int(p["sol"]) == sol)
        ax.scatter(
            long[i],
            cross[i],
            s=161,
            facecolors="none",
            edgecolors=INK,
            linewidths=1.3,
            zorder=5,
        )
        ax.annotate(
            f"Sol {sol}",
            (long[i], cross[i]),
            target,
            fontsize=12,
            color=INK,
            weight="bold",
            arrowprops={"arrowstyle": "-", "color": INK, "shrinkB": 7},
        )
    ax.text(21, 18.3, "Umbrales de ensayo de 12°", color=SUB, fontsize=11)
    text(0.61, 0.732, "¿Qué supera los 12°?", 19, INK, "bold")
    for y, k in zip([0.653, 0.588, 0.523, 0.458], COLORS, strict=True):
        count = sum(p["screen_20"] == k for p in pts)
        text(0.61, y, str(count), 20, COLORS[k], "bold")
        text(0.666, y + 0.003, NAMES[k], 14, INK)
    text(0.61, 0.364, "Sol 1478   /   RMC 73_0", 15, INK, "bold")
    row = next(p for p in pts if p["sol"] == "1478")
    for y, k, name in [
        (0.312, "maximum_deg", "Máxima del terreno"),
        (0.269, "long_deg_20", "Longitudinal"),
        (0.226, "left_deg_20", "Transversal"),
    ]:
        text(0.61, y, name, 13, SUB)
        text(0.833, y, f"{abs(float(row[k])):.2f}°".replace(".", ","), 14, INK, "bold")
    text(
        0.045,
        0.113,
        "Cada punto usa hasta los últimos 20 m del desplazamiento. El sol 1279 carece de recorrido medible. Puede haber puntos superpuestos.",
        11.5,
        INK,
        "bold",
    )
    text(
        0.045,
        0.071,
        "La curva punteada representa 15° de pendiente máxima. Los ejes describen el terreno. Los límites son hipótesis del experimento.",
        11.5,
        SUB,
    )
    text(
        0.045,
        0.03,
        "Fuentes   /   NASA-JPL, Mars 2020 MMGIS, sol 2072   ·   USGS, CTX DEM de Jezero   ·   Cálculo experimental de MARS NAV.",
        10.5,
        SUB,
    )
    fig.savefig(output, dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    draw(args.csv, args.output)

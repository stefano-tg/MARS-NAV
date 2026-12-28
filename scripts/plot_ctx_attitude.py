"""Scatterplots of the C4 grid against paired PLACES quaternions, in degrees."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

from scripts.ctx_attitude import TARGETS

INK, SUB, BLUE, RED = "#102f43", "#3f596b", "#06788a", "#cb4d23"


def num(x, digits=2):
    return f"{x:.{digits}f}".replace(".", ",")


def draw(folder, output):
    with (folder / "attitude.csv").open(encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["status"] == "paired"]
    rpt = json.loads((folder / "attitude.json").read_bytes())
    stats = rpt["scales"]["20m"]["primary"]
    if stats["n"] != len(rows):
        raise ValueError("Mismatched report")
    sol = [int(r["sol"]) for r in rows]
    idx = sol.index(1454)
    blocked = np.array([float(r["20m_tilt"]) > 15 for r in rows])
    fig = plt.figure(figsize=(16, 9), facecolor="white")

    def label(x, y, s, size=13, color=INK, weight="normal"):
        fig.text(x, y, s, size=size, color=color, weight=weight)

    label(
        0.05,
        0.947,
        "MARS NAV    /    JEZERO     •     CTX 20 m     /     NASA PDS PLACES",
        13,
        BLUE,
        "bold",
    )
    label(
        0.05,
        0.878,
        "El relieve y la orientación de Perseverance en 551 posiciones",
        25,
        INK,
        "bold",
    )
    label(
        0.05,
        0.83,
        "Se usó el rumbo publicado del rover para orientar el plano del terreno. Cada punto representa una posición final.",
        14,
        SUB,
    )
    keys = [
        Line2D([], [], ls="none", marker="o", markersize=8, color=color, label=title)
        for title, color in [
            (f"Pendiente CTX ≤15°  ({(~blocked).sum()})", BLUE),
            (f"Pendiente CTX >15°  ({blocked.sum()})", RED),
        ]
    ]
    keys.append(Line2D([], [], ls="--", color=INK, lw=1.4, label="Coincidencia exacta"))
    fig.legend(
        handles=keys,
        ncol=3,
        loc="center left",
        bbox_to_anchor=(0.042, 0.779),
        frameon=False,
        fontsize=12,
    )
    for i, (key, name) in enumerate(
        zip(
            TARGETS,
            ("Cabeceo · pitch", "Balanceo · roll", "Inclinación total · tilt"),
            strict=True,
        )
    ):
        x = np.array([float(r[key]) for r in rows])
        y = np.array([float(r["20m_" + key]) for r in rows])
        ax = fig.add_axes([0.075 + i * 0.312, 0.29, 0.24, 0.423])
        ax.spines[:].set_visible(False)
        ax.set_aspect("equal")
        ax.grid(color="#d4e1e6", lw=0.8)
        ax.set_axisbelow(True)
        ax.set_facecolor("#f3f7f8")
        ax.set_title(name, color=INK, size=14, weight="bold", pad=10)
        ax.set_xlabel("Orientación de PDS (°)", color=SUB, fontsize=12)
        if i == 0:
            ax.set_ylabel("Estimación de MARS NAV (°)", color=SUB, fontsize=12)
        ax.tick_params(colors=SUB, labelsize=10)
        lim = [0, 33] if i == 2 else ([-22, 33] if i == 0 else [-22, 22])
        if min(x.min(), y.min()) < lim[0] or max(x.max(), y.max()) > lim[1]:
            raise ValueError("Point outside plot")
        ax.plot(lim, lim, ls="--", color=INK, lw=1.1)
        ax.set_xlim(*lim)
        ax.set_ylim(*lim)
        for group, color in [(~blocked, BLUE), (blocked, RED)]:
            ax.scatter(
                x[group],
                y[group],
                color=color,
                s=21 if color == BLUE else 31,
                alpha=0.52 if color == BLUE else 0.86,
                edgecolor="white",
                lw=0.25,
            )
        ax.scatter(
            x[idx], y[idx], s=100, facecolors="none", edgecolors=INK, lw=1.7, zorder=6
        )
        ax.annotate(
            "Sol 1454",
            (x[idx], y[idx]),
            xytext=[(9, -18), (-16, 17), (5, 25)][i],
            size=10,
            weight="bold",
            color=INK,
            arrowprops={"arrowstyle": "-", "shrinkB": 6, "color": INK},
        )
        m = stats[key]
        label(
            0.075 + i * 0.312,
            0.201,
            f"MAE  {num(m['mae_deg'])}°     RMSE  {num(m['rmse_deg'])}°",
            13,
            INK,
            "bold",
        )
        label(
            0.075 + i * 0.312,
            0.16,
            f"Sesgo  {num(m['bias_deg'])}°     r  {num(m['pearson'], 3)}",
            12,
            SUB,
        )
    label(
        0.05,
        0.095,
        "Sol 1454   /   Las inclinaciones totales difieren en 0,89°, pero el modelo predice el lado equivocado del balanceo.",
        13,
        RED,
        "bold",
    )
    label(
        0.05,
        0.044,
        "Fuentes   /   USGS, CTX DEM de Jezero    ·    NASA/JPL, MMGIS sol 2072 y PLACES v17.0    ·    Modelo de plano tangente sin validación operacional.",
        10.5,
        SUB,
    )
    fig.savefig(output, dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    draw(args.folder, args.output)

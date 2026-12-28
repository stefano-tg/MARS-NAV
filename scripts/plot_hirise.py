"""Comparison for the 21 CTX-selected cases and the matched cohort."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

INK = "#122e42"
GRAY = "#4d6878"
TEAL = "#007e83"
RUST = "#bc421f"


def num(x):
    return f"{float(x):.2f}".replace(".", ",")


def plot(folder, output):
    data = json.loads((folder / "hirise.json").read_text(encoding="utf8"))
    with (folder / "hirise_21.csv").open(newline="", encoding="utf8") as src:
        rows = list(csv.DictReader(src))
    fig = plt.figure(figsize=(14, 11), facecolor="white")

    def text(x, y, s, size=11, color=INK, weight="normal", **kw):
        fig.text(x, y, s, fontsize=size, color=color, weight=weight, **kw)

    text(
        0.055,
        0.954,
        "MARS NAV     /     JEZERO      •      PERSEVERANCE     /     CTX Y HiRISE",
        12,
        TEAL,
        "bold",
    )
    text(0.055, 0.909, "¿Cuándo cambia la interpretación del relieve?", 24, INK, "bold")
    text(
        0.055,
        0.875,
        "En estos 21 registros el chasis superó 15° y la pendiente de CTX quedó en 15° o menos.",
        14,
        GRAY,
    )
    ax = fig.add_axes([0.106, 0.191, 0.477, 0.598])
    y = np.arange(len(rows))
    ax.set(
        xlim=(0, 30),
        ylim=(len(rows) - 0.5, -0.5),
        xticks=np.arange(0, 31, 5),
        yticks=y,
        yticklabels=[r["sol"] for r in rows],
    )
    ax.set_xticklabels([f"{x}°" for x in range(0, 31, 5)])
    ax.tick_params(length=0, labelsize=11, colors=INK, pad=9)
    ax.spines[:].set_visible(False)
    ax.grid(axis="x", color="#dae4e9", lw=0.8)
    ax.axvline(15, ls="--", color=RUST, lw=1.5)
    for i in y[::2]:
        ax.axhspan(i - 0.5, i + 0.5, color="#f2f6f7", zorder=-1)
    handles = []
    for k, label, marker, color in [
        ("ctx", "CTX 20 m", "s", GRAY),
        ("trn", "HiRISE 1 m", "o", TEAL),
        ("tilt", "Chasis PDS", "|", RUST),
    ]:
        is_rover = k == "tilt"
        ax.scatter(
            [float(r[k]) for r in rows],
            y,
            s=165 if is_rover else 57,
            marker=marker,
            color=color,
            linewidths=2.3 if is_rover else 0.5,
            zorder=5,
        )
        handles.append(
            Line2D(
                [],
                [],
                ls="none",
                marker=marker,
                markersize=13 if is_rover else 8,
                markeredgewidth=2 if is_rover else 1,
                color=color,
                label=label,
            )
        )
    fig.legend(
        handles=handles,
        loc="center left",
        bbox_to_anchor=(0.094, 0.825),
        ncol=3,
        frameon=False,
        fontsize=12,
        handletextpad=0.16,
        columnspacing=1.55,
    )
    text(0.062, 0.82, "Sol", 11, INK, "bold")
    for x, title, key, col in [
        (0.655, "CTX", "ctx", GRAY),
        (0.737, "HiRISE", "trn", TEAL),
        (0.825, "Chasis", "tilt", RUST),
        (0.922, ">15° en 3×3", "above_of_9", INK),
    ]:
        text(x, 0.82, title, 11, col, "bold", ha="center")
        for i, row in enumerate(rows):
            s = f"{row[key]} / 9" if key == "above_of_9" else num(row[key]) + "°"
            text(
                x,
                0.789 - (i + 0.5) * 0.598 / len(rows),
                s,
                10.5,
                col,
                "bold" if key == "above_of_9" and row[key] == "9" else "normal",
                ha="center",
                va="center",
            )
    text(
        0.055,
        0.127,
        "La última columna cuenta cuántas de las nueve celdas HiRISE del entorno superan 15°, incluida la central.",
        11,
        GRAY,
    )
    group = data["groups"]["common"]
    values = "     ·     ".join(
        label + "  " + num(group[key]["tilt"]["mae_deg"]) + "°"
        for key, label in (
            ("ctx", "CTX 20 m"),
            ("trn", "HiRISE 1 m"),
            ("trn20", "HiRISE promediado a 20 m"),
        )
    )
    text(
        0.055,
        0.084,
        f"Error absoluto medio en las {group['ctx']['n']} posiciones comunes",
        13,
        INK,
        "bold",
    )
    text(0.055, 0.055, values, 12, TEAL, "bold")
    text(
        0.055,
        0.021,
        "USGS TRN (2020)    /    USGS CTX (2021)    /    NASA-JPL MMGIS y PDS PLACES v17.0     •     El ángulo del chasis y la pendiente del terreno son magnitudes distintas.",
        9,
        GRAY,
    )
    fig.savefig(output, dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    plot(args.folder, args.output)

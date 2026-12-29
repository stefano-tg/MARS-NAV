"""Build a figure and an offline diagnostic viewer from the archived results."""

import argparse
import base64
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle

INK = "#112e43"
MUTED = "#476278"
TEAL = "#007b7b"
RUST = "#b4411f"


def num(v, d=2):
    return f"{v:.{d}f}".replace(".", ",")


def plot(data, path):
    fig = plt.figure(figsize=(15, 9.4), facecolor="white")

    def label(x, y, s, size=12, c=INK, w="normal", **kwargs):
        fig.text(x, y, s, fontsize=size, color=c, weight=w, **kwargs)

    steps = data["steps_m"]
    stats = data["paired"]
    folds = data["blocked"]["folds"]
    labels = ["CTX 20 m"] + [f"{s} m" for s in steps]
    errors = np.array([stats[k]["tilt"]["mae_deg"] for k in ("ctx", *map(str, steps))])
    best = 1 + np.argmin(errors[1:])
    by_zone = np.array([row["test_mae_by_step"] for row in folds])
    label(
        0.052,
        0.942,
        "MARS NAV     /     JEZERO      •      HiRISE, CTX Y PERSEVERANCE",
        12,
        TEAL,
        "bold",
    )
    label(
        0.052,
        0.873,
        "¿Qué escala se acerca más a la inclinación del rover?",
        25,
        INK,
        "bold",
    )
    label(
        0.052,
        0.819,
        f"Error absoluto medio en {data['common']} posiciones comunes. Cada franja se reservó una vez para evaluar la escala elegida en las demás.",
        13,
        MUTED,
    )
    label(0.052, 0.737, "Todas las posiciones", 16, INK, "bold")
    label(0.471, 0.737, "HiRISE por franja geográfica", 16, INK, "bold")
    label(0.052, 0.694, "CTX como referencia y seis escalas de HiRISE", 11, MUTED)
    label(
        0.471,
        0.694,
        "De oeste a este. El recuadro indica el menor error de cada fila.",
        11,
        MUTED,
    )
    ax = fig.add_axes([0.125, 0.258, 0.263, 0.36])
    colors = [MUTED] + ["#92c6c5"] * len(steps)
    colors[best] = TEAL
    ax.barh(np.arange(len(errors)), errors, color=colors, height=0.57, zorder=2)
    ax.set(
        xlim=(0, 2.92),
        ylim=(len(errors) - 0.5, -0.5),
        yticks=np.arange(len(errors)),
        yticklabels=labels,
        xticks=[0, 1, 2],
        xticklabels=["0°", "1°", "2°"],
    )
    ax.tick_params(length=0, pad=8, labelsize=12, colors=INK)
    ax.spines[:].set_visible(False)
    ax.grid(axis="x", color="#dae5e8")
    for j, v in enumerate(errors):
        ax.text(
            v + 0.065,
            j,
            num(v) + "°",
            va="center",
            fontsize=12,
            color=TEAL if j == best else INK,
            fontweight="bold",
        )
    ax.get_yticklabels()[best].set_fontweight("bold")
    m = fig.add_axes([0.557, 0.258, 0.385, 0.36])
    cm = LinearSegmentedColormap.from_list("heat", ["#d3ece8", "#f3f6f6", "#fbe1cf"])
    m.imshow(by_zone, cmap=cm, aspect="auto", vmin=0.9, vmax=2.6)
    m.set_yticks(
        range(len(folds)), [f"F{i + 1}   n={f['n_test']}" for i, f in enumerate(folds)]
    )
    m.set_xticks(range(len(steps)), [f"{s} m" for s in steps])
    m.xaxis.tick_top()
    m.tick_params(length=0, pad=9, colors=INK, labelsize=11)
    m.spines[:].set_visible(False)
    for i, line in enumerate(by_zone):
        for j, v in enumerate(line):
            win = j == line.argmin()
            m.add_patch(
                Rectangle(
                    (j - 0.475, i - 0.459),
                    0.95,
                    0.918,
                    fill=False,
                    edgecolor=TEAL if win else "white",
                    lw=2 if win else 0.8,
                )
            )
            m.text(
                j,
                i,
                num(v) + "°",
                va="center",
                ha="center",
                color=TEAL if win else INK,
                fontsize=11,
                weight="bold" if win else "normal",
            )
    label(
        0.558,
        0.215,
        "Franjas de 2 km en la proyección CTX   ·   n = posiciones",
        10,
        MUTED,
    )
    fig.add_artist(plt.Line2D([0.052, 0.947], [0.181, 0.181], color="#d7e4e8", lw=1))
    alerts = data["warnings"]["scale"]["mae"]
    a, b = alerts["alert"], alerts["quiet"]
    label(
        0.052,
        0.129,
        f"En {a['n']} posiciones, las escalas discrepan sobre si la pendiente supera 15°.",
        15,
        RUST,
        "bold",
    )
    label(
        0.052,
        0.085,
        f"Esas posiciones reúnen {a['disagree']} de los {a['disagree'] + b['disagree']} desacuerdos entre el mapa de {steps[best - 1]} m y el chasis respecto al umbral. Los otros {b['disagree']} quedan sin aviso.",
        12,
        INK,
    )
    label(
        0.052,
        0.032,
        "USGS TRN y CTX   /   NASA-JPL MMGIS y PDS PLACES v17.0     •     Comparación retrospectiva de posiciones finales. El umbral de 15° es experimental.",
        10,
        MUTED,
    )
    fig.savefig(path, dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = json.loads((args.folder / "terrain_scales.json").read_text(encoding="utf8"))
    args.output.mkdir(exist_ok=True, parents=True)
    png = args.output / "MARS_NAV_seis_escalas.png"
    plot(data, png)
    with (args.folder / "terrain_scales.csv").open(encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f))
    template = (
        Path(__file__).with_name("terrain_viewer.html").read_text(encoding="utf8")
    )
    html = template.replace(
        "@@FIGURE@@", base64.b64encode(png.read_bytes()).decode()
    ).replace("@@ROWS@@", json.dumps(rows).replace("<", "\\u003c"))
    (args.output / "MARS_NAV_explorador_escalas.html").write_text(html, encoding="utf8")

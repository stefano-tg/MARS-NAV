"""Plot the controlled 20 m reroutes with a local view of the 12-degree change."""

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap
from matplotlib.lines import Line2D

from scripts.ctx_direction import DOCS, INPUTS
from scripts.ctx_scale import NATIVE, grids, verify
from scripts.plot_ctx_direction import COLORS, INK, SUB


def plot(native, file, output):
    verify(DOCS / "scale.json", INPUTS["scale.json"])
    archive = json.loads((DOCS / "scale.json").read_bytes())["replanned"]["mission"][
        NATIVE
    ]
    variants = json.loads(file.read_bytes())["mission"]
    g = grids(native)[NATIVE]
    a, b, c = [
        np.asarray(x["path"])
        for x in (archive, variants["cross_12"], variants["cross_8"])
    ]
    origin = a[0]

    def relative(rc):
        return (rc - origin)[..., ::-1] * [20, -20]

    delta = set(map(tuple, a)) - set(map(tuple, b))
    center = np.rint(np.mean(list(delta), axis=0)).astype(int)
    colors = [INK, COLORS["L"], COLORS["T"]]
    fig = plt.figure(figsize=(16, 9))

    def note(x, y, s, n=13, c=INK, b=False):
        fig.text(x, y, s, size=n, color=c, weight="bold" if b else "normal")

    note(
        0.045,
        0.943,
        "MARS NAV    /    JEZERO     •     CTX 20 m     /     PLANIFICACIÓN EXPERIMENTAL",
        13,
        colors[1],
        True,
    )
    note(
        0.045,
        0.872,
        "Un límite lateral de 8° cambia el recorrido regional",
        25,
        INK,
        True,
    )
    note(
        0.045,
        0.819,
        "A* equilibrado entre las celdas de los soles 13 y 2072. Las tres simulaciones conservan las restricciones originales.",
        14,
        SUB,
    )
    left = fig.add_axes([0.072, 0.258, 0.46, 0.463])
    right = fig.add_axes([0.603, 0.258, 0.326, 0.463])
    for ax, title in [
        (left, "Recorrido regional"),
        (right, "Detalle del desvío con 12° en ambos ejes"),
    ]:
        ax.set_aspect("equal")
        ax.set_facecolor("#f1f6f8")
        ax.spines[:].set_visible(False)
        ax.tick_params(labelsize=11, colors=SUB)
        ax.set_title(title, size=14, color=INK, weight="bold", loc="left", pad=12)
        ax.set_axisbelow(True)
        ax.grid(color="#c6d4dc", alpha=0.55)
    r, col = center
    area = g["risk"][r - 6 : r + 7, col - 8 : col + 9]
    right.imshow(
        (area == 4).astype(int),
        extent=(-170, 170, -130, 130),
        origin="upper",
        cmap=ListedColormap(["#f2f6f7", "#e8c0ae"]),
        vmin=0,
        vmax=1,
        interpolation="nearest",
    )
    right.set(
        xlim=(-170, 170),
        ylim=(-130, 130),
        xlabel="Este local (m)",
        ylabel="Norte local (m)",
    )
    left.set(
        xlim=(-13.4, 1.2),
        ylim=(-9.8, 5.35),
        xlabel="Este desde el inicio (km)",
        ylabel="Norte desde el inicio (km)",
    )
    for i, p in enumerate([a, b, c]):
        style = {
            "color": colors[i],
            "ls": "--" if i == 1 else "-",
            "lw": [3.8, 2.0, 2.6][i],
        }
        left.plot(*(relative(p) / 1000).T, **style)
        if i != 2:
            right.plot(*((p - center)[:, ::-1] * [20, -20]).T, **style)
    left.scatter(
        *(relative(center) / 1000),
        s=180,
        facecolor="none",
        edgecolor=colors[1],
        lw=2,
        zorder=5,
    )
    left.annotate(
        "Detalle",
        relative(center) / 1000,
        xytext=(-9.3, 4),
        arrowprops={"arrowstyle": "-", "color": colors[1], "shrinkB": 9},
        color=colors[1],
        weight="bold",
    )
    for i, lab in [(0, "Inicio"), (-1, "Fin")]:
        pt = relative(a[i]) / 1000
        left.scatter(*pt, edgecolors=INK, facecolors="white", s=80, zorder=6)
        left.annotate(
            lab,
            pt,
            xytext=(-22, 13) if i == 0 else (22, -10),
            textcoords="offset points",
            color=INK,
            weight="bold",
        )
    note(0.61, 0.177, "Sombreado salmón   /   Pendiente del terreno > 15°", 11.5, SUB)
    labels = [
        "Control C4",
        "12° longitudinal y 12° lateral",
        "12° longitudinal y 8° lateral",
    ]
    handles = [
        Line2D(
            [],
            [],
            lw=3,
            color=color,
            ls="--" if i == 1 else "-",
            label=f"{label}   ·   {variant['length_m'] / 1000:.3f} km".replace(
                ".", ","
            ),
        )
        for i, (color, label, variant) in enumerate(
            zip(colors, labels, variants.values(), strict=True)
        )
    ]
    fig.legend(
        handles=handles,
        loc="center",
        bbox_to_anchor=(0.51, 0.115),
        frameon=False,
        ncol=3,
        fontsize=12.5,
    )
    note(
        0.045,
        0.047,
        f"Origen del detalle en fila {r}, columna {col} de CTX. Datos de USGS y extremos NASA/JPL. Resultados simulados sin validación operacional.",
        11,
        SUB,
    )
    fig.savefig(output, dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("native", "file", "output"):
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    plot(a.native, a.file, a.output)

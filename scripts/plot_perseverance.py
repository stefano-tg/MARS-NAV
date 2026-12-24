"""Draw the audited MMGIS polylines and A* cell centers at two spatial scales."""

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pyproj
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D

from scripts.compare_perseverance import centers, chain, data, inputs

INK, SUB, BLUE, RED = "#102e40", "#425d6a", "#007d9b", "#c84521"


def number(value, precision=2):
    return f"{value:.{precision}f}".replace(".", ",")


def plot(folder, result, output):
    inputs(folder, False)
    cases = json.loads(result.read_bytes())["cases"]
    grid = data()
    proj = pyproj.Proj(grid["crs"].to_wkt())
    w, lines, _ = chain(
        *[
            json.loads((folder / name).read_bytes())
            for name in ("M20_waypoints.json", "M20_traverse.json")
        ]
    )
    index = {v["RMC"]: i for i, v in enumerate(w)}
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "text.color": INK,
            "axes.labelcolor": SUB,
            "xtick.color": SUB,
            "ytick.color": SUB,
            "font.size": 11,
            "path.simplify": False,
        }
    )
    fig = plt.figure(figsize=(16, 9), facecolor="white")

    def label(x, y, s, sz, bold=False, color=INK):
        fig.text(x, y, s, size=sz, weight="bold" if bold else "normal", color=color)

    label(
        0.042,
        0.947,
        "MARS NAV    /    JEZERO     •     COMPARACIÓN CARTOGRÁFICA",
        12,
        True,
        BLUE,
    )
    label(
        0.042,
        0.883,
        "Perseverance y dos rutas calculadas en la rejilla de Jezero",
        24,
        True,
    )
    label(
        0.042,
        0.839,
        "Perfil equilibrado sobre la rejilla CTX de 100 m. El planificador conecta centros de celda y omite las paradas científicas.",
        14,
        False,
        SUB,
    )
    handles = [
        Line2D([], [], color=color, lw=3, ls=style, label=name)
        for color, style, name in [
            (INK, "-", "Perseverance · NASA/JPL"),
            (BLUE, "-", "MARS NAV · V9"),
            (RED, "--", "MARS NAV · experimental"),
        ]
    ]
    fig.legend(
        handles=handles,
        loc="center left",
        bbox_to_anchor=(0.033, 0.792),
        frameon=False,
        ncol=3,
        fontsize=13,
        handlelength=3,
    )
    for key, left, width, scale, xlim, ylim, heading in [
        (
            "mission",
            0.064,
            0.591,
            1000,
            (-14, 1.5),
            (-2, 6.5),
            "Jezero   /   Soles 13–2072",
        ),
        (
            "hawksbill",
            0.716,
            0.239,
            1,
            (-270, 70),
            (-440, 20),
            "Hawksbill Gap   /   Soles 537–542",
        ),
    ]:
        c = cases[key]
        ia, ib = (index[r] for r in c["rmc"])
        origin = np.asarray(proj(w[ia]["lon"], w[ia]["lat"]))
        parts = []
        for line in lines[ia:ib]:
            coords = np.asarray(line["geometry"]["coordinates"])
            parts.append((np.array(proj(*coords[:, :2].T)).T - origin) / scale)
        ax = fig.add_axes([left, 0.262, width, 0.467])
        ax.set(
            xlim=xlim, ylim=ylim, aspect="equal", facecolor="#f4f8f9", axisbelow=True
        )
        units = "km" if scale == 1000 else "m"
        ax.set_xlabel(f"Este relativo al inicio ({units})")
        ax.set_ylabel(f"Norte relativo al inicio ({units})")
        ax.grid(color="#d2e1e5", linewidth=0.85)
        ax.spines[:].set_visible(False)
        ax.set_title(heading, loc="left", pad=10, fontsize=14, fontweight="bold")
        v9, exp = (c["routes"][k + "/equilibrada"] for k in ("v9", "science"))
        for r, color, lw, ls in [(v9, BLUE, 3.5, "-"), (exp, RED, 2.5, (0, (4, 2)))]:
            p = (centers(r["path"], grid) - origin) / scale
            ax.plot(*p.T, lw=lw, ls=ls, color=color, zorder=3)
        ax.add_collection(LineCollection(parts, colors=INK, linewidths=1.9, zorder=4))
        for p, marker in [(parts[0][0], "o"), (parts[-1][-1], "s")]:
            ax.scatter(
                *p,
                marker=marker,
                s=48,
                c="white",
                edgecolors=INK,
                linewidths=2,
                zorder=5,
            )
        if key == "mission":
            ctrl = next(v for v in w if v["RMC"] == "73_0")
            pt = (np.array(proj(ctrl["lon"], ctrl["lat"])) - origin) / scale
            ax.scatter(*pt, marker="X", s=120, c=RED, edgecolors="white", zorder=6)
            ax.annotate(
                "Sol 1478 · celda bloqueada",
                pt,
                xytext=(-10, -1.58),
                color=RED,
                weight="bold",
                arrowprops={"arrowstyle": "-", "color": RED},
                zorder=7,
            )
            label(left, 0.158, "Longitud proyectada", 13, True)
            for x, name, row, color in [
                (left, "JPL", c["jpl"], INK),
                (0.25, "V9", v9, BLUE),
                (0.393, "Experimental", exp, RED),
            ]:
                label(
                    x,
                    0.121,
                    f"{name}   {number(row['projected_m'] / scale, 3)} km",
                    13,
                    True,
                    color,
                )
        else:
            label(left - 0.016, 0.158, "Separación media simétrica", 13, True)
            label(
                left - 0.016,
                0.121,
                "V9   " + number(v9["symmetric_mean_m"]) + " m",
                12,
                True,
                BLUE,
            )
            label(
                left + 0.072,
                0.121,
                "Experimental   " + number(exp["symmetric_mean_m"]) + " m",
                12,
                True,
                RED,
            )
    label(
        0.042,
        0.064,
        "○ Inicio   □ Fin      •      Las escalas son distintas. La cercanía entre líneas no demuestra seguridad ni eficiencia operativa.",
        11,
        True,
    )
    label(
        0.042,
        0.031,
        "Fuente de la traza y los puntos finales · NASA/JPL, Mars 2020 MMGIS, sol 2072.    Cálculo · MARS NAV, rama experimental, sin penalización Aeb.",
        10,
        False,
        SUB,
    )
    fig.savefig(output, dpi=190)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "result", "output"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    plot(a.folder, a.result, a.output)

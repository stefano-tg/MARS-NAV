
from pathlib import Path
import numpy as np
import rasterio
import matplotlib.pyplot as plt

from scipy.ndimage import gaussian_filter
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Patch

BASE = Path(__file__).resolve().parents[1]
DATA = BASE / "data" / "processed"

INPUT = DATA / "jezero_dem_2km.tif"
OUTPUT = DATA / "jezero_risk_map.tif"
PREVIEW = DATA / "jezero_risk_map.png"

# Suavizado espacial experimental: sigma de 2 pixeles
SIGMA = 2.0

with rasterio.open(INPUT) as src:
    dem = src.read(1, masked=True)
    valid = ~np.ma.getmaskarray(dem)

    if not np.any(valid):
        raise RuntimeError("El DEM no tiene celdas validas")

    arr = dem.filled(0).astype(np.float64)

    # Suavizado normalizado para evitar que NoData
    # contamine las elevaciones vecinas.
    weights = gaussian_filter(
        valid.astype(np.float64), sigma=SIGMA
    )

    weighted = gaussian_filter(
        arr, sigma=SIGMA
    )

    smooth = np.full(
        arr.shape, np.nan, dtype=np.float64
    )

    good = valid & (weights > 1e-6)
    smooth[good] = (
        weighted[good] / weights[good]
    )

    # Derivadas de elevacion en metros
    dz_dy, dz_dx = np.gradient(
        smooth,
        abs(src.res[1]),
        abs(src.res[0])
    )

    slope = np.degrees(
        np.arctan(np.hypot(dz_dx, dz_dy))
    )

    valid_slope = good & np.isfinite(slope)

    # 0 = sin datos
    # 1 = baja, 2 = moderada
    # 3 = alta, 4 = restringida
    risk = np.zeros(arr.shape, dtype=np.uint8)

    risk[valid_slope] = 1
    risk[valid_slope & (slope > 5)] = 2
    risk[valid_slope & (slope > 10)] = 3
    risk[valid_slope & (slope > 15)] = 4

    profile = src.profile.copy()
    profile.update(
        dtype="uint8",
        nodata=0,
        compress="deflate",
        count=1
    )

    with rasterio.open(OUTPUT, "w", **profile) as dst:
        dst.write(risk, 1)

    colors = [
        "#278c58",
        "#e4c047",
        "#e98933",
        "#c64141"
    ]

    cmap = ListedColormap(colors)
    cmap.set_bad("#555555")
    norm = BoundaryNorm(
        [0.5, 1.5, 2.5, 3.5, 4.5], cmap.N
    )

    image = np.ma.masked_where(risk == 0, risk)

    fig, ax = plt.subplots(figsize=(9, 9))
    ax.imshow(
        image, cmap=cmap,
        norm=norm, interpolation="nearest"
    )

    ax.set_title(
        "MARS NAV - Riesgos por pendiente"
    )

    ax.set_xlabel("Columna del raster")
    ax.set_ylabel("Fila del raster")

    labels = [
        "Baja: 0-5 grados",
        "Moderada: 5-10 grados",
        "Alta: 10-15 grados",
        "Restringida: mas de 15 grados"
    ]

    legend = [
        Patch(facecolor=c, label=l)
        for c, l in zip(colors, labels)
    ]

    ax.legend(
        handles=legend,
        loc="upper right",
        fontsize=8
    )

    plt.tight_layout()
    plt.savefig(PREVIEW, dpi=160)
    plt.close()

    print("\nMARS NAV - MAPA DE RIESGOS")
    print("-" * 40)
    print("Suavizado sigma:", SIGMA)
    print("Pendiente media:",
          round(float(np.nanmean(slope)), 2))

    total = int(np.count_nonzero(valid_slope))

    for category, label in enumerate(labels, 1):
        count = int(np.count_nonzero(risk == category))
        percent = (count / total * 100) if total else 0
        print(f"{label}: {percent:.2f}%")

    print("\nARCHIVOS GENERADOS")
    print(OUTPUT)
    print(PREVIEW)

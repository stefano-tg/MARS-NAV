
from pathlib import Path

import numpy as np
import rasterio
import matplotlib.pyplot as plt

from rasterio.windows import Window
from rasterio.windows import transform as window_transform

# =========================================
# MARS NAV - PROCESAMIENTO DEL TERRENO
# =========================================

BASE = Path(__file__).resolve().parents[1]

INPUT = (
    BASE / "data" / "raw" /
    "DTEEC_048842_1985_048908_1985_U01.IMG"
)

OUTPUT = BASE / "data" / "processed"
OUTPUT.mkdir(parents=True, exist_ok=True)

DEM_FILE = OUTPUT / "jezero_dem_2km.tif"
SLOPE_FILE = OUTPUT / "jezero_slope_2km.tif"
IMAGE_FILE = OUTPUT / "jezero_analysis.png"

NODATA = -9999.0
SIZE_METERS = 2000

print("=" * 50)
print("MARS NAV - ANALISIS CIENTIFICO")
print("=" * 50)

with rasterio.open(INPUT) as src:

    # Dimension del recorte en pixeles
    pixel_size = abs(src.res[0])

    n = round(SIZE_METERS / pixel_size)

    n = min(n, src.width, src.height)

    # Seleccion central inicial
    col = (src.width - n) // 2
    row = (src.height - n) // 2

    window = Window(col, row, n, n)

    # Leer solamente la region elegida
    masked_dem = src.read(
        1,
        window=window,
        masked=True
    )

    dem = masked_dem.filled(np.nan).astype(
        np.float32
    )

    valid = np.isfinite(dem)

    transform = window_transform(
        window,
        src.transform
    )

    profile = src.profile.copy()

    profile.update(
        driver="GTiff",
        height=n,
        width=n,
        count=1,
        dtype="float32",
        transform=transform,
        nodata=NODATA,
        compress="deflate"
    )

    # Guardar DEM recortado
    with rasterio.open(DEM_FILE, "w", **profile) as dst:
        dst.write(
            np.where(valid, dem, NODATA),
            1
        )

    if not np.any(valid):
        raise RuntimeError(
            "La region seleccionada no tiene elevaciones validas."
        )

    print("\nDEM RECORTADO")
    print("Pixeles:", n, "x", n)
    print("Resolucion:", src.res)
    print("Cobertura valida:",
          round(valid.mean() * 100, 2), "%")

    print("Elevacion minima:",
          round(float(np.nanmin(dem)), 2), "m")

    print("Elevacion maxima:",
          round(float(np.nanmax(dem)), 2), "m")

    # =====================================
    # CALCULO DE PENDIENTES
    # =====================================

    # La fila del raster aumenta hacia el sur.
    # El signo no altera la magnitud de la pendiente.
    dz_dy, dz_dx = np.gradient(
        dem,
        abs(src.res[1]),
        abs(src.res[0])
    )

    gradient = np.sqrt(
        dz_dx ** 2 + dz_dy ** 2
    )

    slope = np.degrees(
        np.arctan(gradient)
    )

    slope[~np.isfinite(slope)] = np.nan

    with rasterio.open(SLOPE_FILE, "w", **profile) as dst:
        dst.write(
            np.where(
                np.isfinite(slope),
                slope,
                NODATA
            ).astype(np.float32),
            1
        )

    valid_slope = np.isfinite(slope)

    if not np.any(valid_slope):
        raise RuntimeError(
            "No se pudieron calcular pendientes validas."
        )

    print("\nPENDIENTES")
    print("Pendiente minima:",
          round(float(np.nanmin(slope)), 2), "grados")

    print("Pendiente maxima:",
          round(float(np.nanmax(slope)), 2), "grados")

    print("Pendiente media:",
          round(float(np.nanmean(slope)), 2), "grados")

    # =====================================
    # VISUALIZACION
    # =====================================

    fig, axes = plt.subplots(
        1, 2,
        figsize=(14, 7)
    )

    dem_view = np.ma.masked_invalid(dem)
    slope_view = np.ma.masked_invalid(slope)

    im1 = axes[0].imshow(
        dem_view,
        cmap="terrain",
        interpolation="nearest"
    )

    axes[0].set_title(
        "MARS NAV - Elevacion de Jezero"
    )

    fig.colorbar(
        im1,
        ax=axes[0],
        label="Elevacion (m)"
    )

    im2 = axes[1].imshow(
        slope_view,
        cmap="inferno",
        vmin=0,
        vmax=30,
        interpolation="nearest"
    )

    axes[1].set_title(
        "MARS NAV - Pendiente del terreno"
    )

    fig.colorbar(
        im2,
        ax=axes[1],
        label="Pendiente (grados)"
    )

    for ax in axes:
        ax.set_xlabel("Columna del raster")
        ax.set_ylabel("Fila del raster")

    plt.tight_layout()

    plt.savefig(
        IMAGE_FILE,
        dpi=180,
        bbox_inches="tight"
    )

    plt.close(fig)

print("\nARCHIVOS GENERADOS:")
print(DEM_FILE)
print(SLOPE_FILE)
print(IMAGE_FILE)

print("\nPROCESAMIENTO FINALIZADO")

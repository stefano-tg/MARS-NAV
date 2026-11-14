
from pathlib import Path

import numpy as np
import rasterio
import matplotlib.pyplot as plt

from PIL import Image
from rasterio.enums import Resampling
from rasterio.windows import from_bounds

# ==========================================
# MARS NAV - ALINEACION HIRISE V3
# Lectura directa de ventana espacial
# ==========================================

BASE = Path(__file__).resolve().parents[1]

RAW = BASE / "data" / "raw"
OUT = BASE / "data" / "processed"

ORTHO = RAW / "ESP_048842_1985_RED_C_01_ORTHO.JP2"
DEM = OUT / "jezero_dem_2km.tif"

TIF_OUT = OUT / "jezero_ortho_aligned_2km.tif"
PNG_OUT = OUT / "jezero_ortho_aligned_2km.png"
CHECK_OUT = OUT / "jezero_alignment_check.png"

OUT.mkdir(parents=True, exist_ok=True)


def make_hillshade(elevation, dx, dy):
    """Generar relieve sombreado para comparar."""

    gy, gx = np.gradient(elevation, dy, dx)

    azimuth = np.radians(315)
    altitude = np.radians(45)

    slope = np.arctan(np.hypot(gx, gy))
    aspect = np.arctan2(-gx, gy)

    shade = (
        np.sin(altitude) * np.cos(slope)
        + np.cos(altitude)
        * np.sin(slope)
        * np.cos(azimuth - aspect)
    )

    return np.clip(shade, 0, 1)


def main():

    print("=" * 60)
    print("MARS NAV - ALINEACION HIRISE V3")
    print("=" * 60)

    if not ORTHO.exists():
        raise FileNotFoundError(ORTHO)

    if not DEM.exists():
        raise FileNotFoundError(DEM)

    with rasterio.open(DEM) as ref, \
         rasterio.open(ORTHO) as src:

        print("\nDEM:", ref.width, "x", ref.height)
        print("ORTO:", src.width, "x", src.height)

        print("\nResolucion DEM:", ref.res)
        print("Resolucion ORTO:", src.res)

        # Comprobar resolucion y orientacion
        if not np.allclose(
            ref.res, src.res, rtol=0, atol=1e-6
        ):
            raise RuntimeError(
                "Las resoluciones no coinciden."
            )

        if not np.allclose(
            [ref.transform.b, ref.transform.d],
            [0, 0],
            atol=1e-10
        ):
            raise RuntimeError(
                "La grilla DEM tiene rotacion."
            )

        if not np.allclose(
            [src.transform.b, src.transform.d],
            [0, 0],
            atol=1e-10
        ):
            raise RuntimeError(
                "La grilla ORTO tiene rotacion."
            )

        # ==================================
        # COMPROBAR INTERSECCION NUMERICA
        # ==================================

        overlap_left = max(
            ref.bounds.left, src.bounds.left
        )
        overlap_right = min(
            ref.bounds.right, src.bounds.right
        )
        overlap_bottom = max(
            ref.bounds.bottom, src.bounds.bottom
        )
        overlap_top = min(
            ref.bounds.top, src.bounds.top
        )

        if (
            overlap_left >= overlap_right
            or overlap_bottom >= overlap_top
        ):
            raise RuntimeError(
                "Las extensiones numericas no coinciden."
            )

        print("\nInterseccion numerica: SI")

        # ==================================
        # OBTENER VENTANA DE LA ORTOIMAGEN
        # ==================================

        # IMPORTANTE:
        # Se asume provisionalmente que ambos
        # productos comparten el mismo espacio
        # cartesiano en metros.
        #
        # NO se realiza reproyeccion CRS.
        #
        # La transformacion final debe
        # validarse geograficamente.

        window = from_bounds(
            left=ref.bounds.left,
            bottom=ref.bounds.bottom,
            right=ref.bounds.right,
            top=ref.bounds.top,
            transform=src.transform
        )

        print("\nVentana original:")
        print("Columna:", window.col_off)
        print("Fila:", window.row_off)
        print("Ancho:", window.width)
        print("Alto:", window.height)

        # ==================================
        # LEER SOLO EL AREA NECESARIA
        # ==================================

        image = src.read(
            1,
            window=window,
            out_shape=(ref.height, ref.width),
            resampling=Resampling.bilinear,
            masked=True,
            boundless=True
        )

        
        # Convertir la imagen uint8 a float32
        # antes de utilizar valores NaN.
        image_float = image.astype(np.float32)

        valid = (
            ~np.ma.getmaskarray(image_float)
            & np.isfinite(image_float.filled(np.nan))
        )


        coverage = 100.0 * np.mean(valid)

        print(
            "\nCobertura de pixeles:",
            f"{coverage:.2f}%"
        )

        if coverage < 95:
            raise RuntimeError(
                "Cobertura insuficiente. "
                "Revisar la ventana espacial."
            )

        
        aligned = image_float.filled(np.nan)


        # ==================================
        # GUARDAR TIF EN GRILLA DEL DEM
        # ==================================

        profile = ref.profile.copy()

        profile.update(
            driver="GTiff",
            height=ref.height,
            width=ref.width,
            count=1,
            dtype="float32",
            nodata=-9999.0,
            compress="deflate"
        )

        with rasterio.open(
            TIF_OUT, "w", **profile
        ) as dst:

            dst.write(
                np.where(
                    valid, aligned, -9999.0
                ).astype(np.float32),
                1
            )

            dst.update_tags(
                ALIGNMENT_STATUS="PROVISIONAL",
                METHOD="NUMERIC_GRID_WINDOW",
                VALIDATION="PENDING",
                SOURCE=ORTHO.name
            )

        # ==================================
        # PREPARAR IMAGEN WEB
        # ==================================

        values = aligned[valid]

        low, high = np.percentile(
            values, [2, 98]
        )

        if high <= low:
            high = low + 1.0

        normalized = np.clip(
            (aligned - low) / (high - low),
            0,
            1
        )

        normalized = np.nan_to_num(
            normalized, nan=0
        )

        gray = (
            normalized * 255
        ).astype(np.uint8)

        alpha = np.where(
            valid, 255, 0
        ).astype(np.uint8)

        rgba = np.dstack(
            [gray, gray, gray, alpha]
        )

        Image.fromarray(
            rgba
        ).save(PNG_OUT)

        # ==================================
        # VERIFICAR CONTRA EL RELIEVE DEM
        # ==================================

        dem = ref.read(
            1, masked=True
        ).filled(np.nan)

        if not np.all(np.isfinite(dem)):
            raise RuntimeError(
                "DEM contiene valores invalidos."
            )

        shade = make_hillshade(
            dem,
            abs(ref.res[0]),
            abs(ref.res[1])
        )

        fig, axes = plt.subplots(
            1, 3, figsize=(16, 6)
        )

        axes[0].imshow(
            gray,
            cmap="gray"
        )
        axes[0].set_title(
            "Ortoimagen HiRISE"
        )

        axes[1].imshow(
            shade,
            cmap="gray"
        )
        axes[1].set_title(
            "Relieve DEM"
        )

        axes[2].imshow(
            gray,
            cmap="gray"
        )
        axes[2].imshow(
            shade,
            cmap="magma",
            alpha=0.35
        )
        axes[2].set_title(
            "Superposicion provisional"
        )

        for ax in axes:
            ax.axis("off")

        plt.tight_layout()

        plt.savefig(
            CHECK_OUT,
            dpi=150
        )

        plt.close()

    print("\nARCHIVOS GENERADOS:")
    print(TIF_OUT)
    print(PNG_OUT)
    print(CHECK_OUT)

    print("\nMARS NAV - PROCESO COMPLETADO")
    print(
        "ATENCION: alineacion pendiente "
        "de validacion geodesica y visual."
    )


if __name__ == "__main__":
    main()

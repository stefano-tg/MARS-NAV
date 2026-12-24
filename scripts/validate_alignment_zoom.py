"""MARS NAV: manual landmark registration QC, DEM hillshade vs aligned HiRISE.

Run from project root:
    python scripts/validate_alignment.py

Requires numpy, rasterio, matplotlib, scipy. Interactive Matplotlib window.
Markers on imagery are *manual* correspondences. No automatic ground truth.
"""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import LightSource

ROOT = Path(__file__).resolve().parents[1]
DEM_PATH = ROOT / 'data' / 'processed' / 'jezero_dem_2km.tif'
ORTHO_PATH = ROOT / 'data' / 'processed' / 'jezero_ortho_aligned_2km.tif'
OUTPUT = ROOT / 'data' / 'validation'
MIN_POINTS = 6
RECOMMENDED_POINTS = 10


def normalize_image(image: np.ndarray) -> np.ndarray:
    a = np.asarray(image, dtype=np.float64)
    finite = np.isfinite(a)
    if not np.any(finite):
        raise ValueError('La imagen no contiene valores válidos.')
    lo, hi = np.percentile(a[finite], [2, 98])
    if hi <= lo:
        hi = lo + 1.0
    return np.clip((a - lo) / (hi - lo), 0, 1)


def read_data():
    if not DEM_PATH.exists() or not ORTHO_PATH.exists():
        raise FileNotFoundError(
            'Faltan los archivos .tif. Deben existir:\n'
            f'  {DEM_PATH}\n  {ORTHO_PATH}\n'
            'Ejecuta desde la carpeta raíz MARS-NAV.'
        )
    with rasterio.open(DEM_PATH) as ds:
        dem = ds.read(1, masked=True).astype('float64').filled(np.nan)
        transform = ds.transform
        pixel_x = abs(float(ds.res[0]))
        pixel_y = abs(float(ds.res[1]))
        dem_crs = str(ds.crs) if ds.crs else None
    with rasterio.open(ORTHO_PATH) as ds:
        if ds.count >= 3:
            r, g, b = [ds.read(i).astype('float64') for i in range(1, 4)]
            ortho = .2126*r + .7152*g + .0722*b
        else:
            ortho = ds.read(1).astype('float64')
        ortho_transform = ds.transform
        ortho_crs = str(ds.crs) if ds.crs else None
    if dem.shape != ortho.shape:
        raise ValueError(f'Los rásteres no tienen el mismo tamaño: {dem.shape} vs {ortho.shape}')
    # Fill isolated voids with a median height for *display only*, not for measurement.
    valid = np.isfinite(dem)
    display_dem = np.where(valid, dem, np.nanmedian(dem))
    ls = LightSource(azdeg=315, altdeg=45)
    hill = ls.hillshade(display_dem, vert_exag=1, dx=pixel_x, dy=pixel_y)
    return {
        'hill': hill,
        'ortho': normalize_image(ortho),
        'shape': dem.shape,
        'pixel_size_x_m': pixel_x,
        'pixel_size_y_m': pixel_y,
        'dem_transform': tuple(transform),
        'ortho_transform': tuple(ortho_transform),
        'dem_crs': dem_crs,
        'ortho_crs': ortho_crs,
    }


def select_landmarks(hill, ortho, label="HiRISE", minimum=MIN_POINTS):
    pairs = []
    pending = None
    fig, axes = plt.subplots(1, 2, figsize=(15, 8), constrained_layout=True)
    ax_dem, ax_ortho = axes
    for ax, im, name in zip(axes, [hill, ortho], ['DEM: sombreado del relieve', f'{label}: ortoimagen']):
        ax.imshow(im, cmap='gray', origin='upper', interpolation='nearest')
        ax.set_title(name, fontsize=12)
        ax.set_xlabel('Columna (píxeles)')
        ax.set_ylabel('Fila (píxeles)')
    info = fig.suptitle(f'Rueda: zoom en cada imagen · R: restablecer · DEM → {label} · Enter: terminar', fontsize=11)
    annotations = []

    def redraw():
        nonlocal annotations
        for obj in annotations:
            obj.remove()
        annotations = []
        for i, (d, o) in enumerate(pairs, start=1):
            for ax, xy in ((ax_dem, d), (ax_ortho, o)):
                artists = ax.plot(xy[0], xy[1], '+', ms=11, mew=2, color='#ffb74d')
                annotations.extend(artists)
                annotations.append(ax.text(xy[0] + 9, xy[1] - 8, str(i), color='white', fontsize=9,
                                           bbox={'facecolor': '#111111', 'alpha': .65, 'edgecolor': 'none', 'pad': 1}))
        if pending is not None:
            annotations.extend(ax_dem.plot(pending[0], pending[1], 'o', ms=9, mfc='none', mec='#00e5ff', mew=2))
        info.set_text(f'Pares: {len(pairs)} · ' + (f'Ahora clic en {label} (derecha)' if pending is not None
                           else 'Selecciona punto en DEM (izquierda)') + ' · Rueda: zoom · R: reiniciar zoom · Enter: terminar · Backspace: deshacer')
        fig.canvas.draw_idle()

    def on_click(event):
        nonlocal pending
        if event.xdata is None or event.ydata is None or event.button != 1:
            return
        if pending is None:
            if event.inaxes is not ax_dem:
                return
            pending = (float(event.xdata), float(event.ydata))
        else:
            if event.inaxes is not ax_ortho:
                return
            pairs.append((pending, (float(event.xdata), float(event.ydata))))
            pending = None
        redraw()

    def on_key(event):
        nonlocal pending
        if event.key in ('backspace', 'delete'):
            if pending is not None:
                pending = None
            elif pairs:
                pairs.pop()
            redraw()
        elif event.key in ('enter', 'return'):
            if pending is not None:
                print('Completa el par pendiente en la imagen derecha antes de finalizar.')
                return
            if len(pairs) < minimum:
                print(f'Selecciona al menos {minimum} pares (actual: {len(pairs)}).')
                return
            plt.close(fig)

    # Zoom preciso e independiente por panel; no cambia las coordenadas de los puntos.
    full_h, full_w = hill.shape

    def zoom_at(ax, x, y, factor):
        left, right = ax.get_xlim()
        bottom, top = ax.get_ylim()
        width = min(full_w, max(12, abs(right-left)*factor))
        height = min(full_h, max(12, abs(bottom-top)*factor))
        cx = min(max(x, width/2), full_w-width/2)
        cy = min(max(y, height/2), full_h-height/2)
        ax.set_xlim(cx-width/2, cx+width/2)
        ax.set_ylim(cy+height/2, cy-height/2)
        fig.canvas.draw_idle()

    def on_scroll(event):
        if event.inaxes not in axes or event.xdata is None or event.ydata is None:
            return
        zoom_at(event.inaxes, event.xdata, event.ydata, 1/1.4 if event.step > 0 else 1.4)

    old_on_key = on_key
    def on_key_zoom(event):
        if event.key in ('r', 'home'):
            for ax in axes:
                ax.set_xlim(-0.5, full_w-0.5)
                ax.set_ylim(full_h-0.5, -0.5)
            fig.canvas.draw_idle()
        else:
            old_on_key(event)

    fig.canvas.mpl_connect('scroll_event', on_scroll)
    fig.canvas.mpl_connect('button_press_event', on_click)
    fig.canvas.mpl_connect('key_press_event', on_key_zoom)
    redraw()
    plt.show(block=True)
    if len(pairs) < minimum:
        raise RuntimeError(f'Se necesitan al menos {minimum} pares. Solo se marcaron {len(pairs)}.')
    return np.asarray(pairs, dtype=np.float64)


def compute_report(points, data):
    # positive displacement means feature appears right/down in HiRISE relative to DEM.
    delta = points[:, 1, :] - points[:, 0, :]
    dx = delta[:, 0]
    dy = delta[:, 1]
    sx, sy = data['pixel_size_x_m'], data['pixel_size_y_m']
    raw_dist_m = np.hypot(dx*sx, dy*sy)
    raw_dist_px = np.hypot(dx, dy)
    median_dx, median_dy = np.median(delta, axis=0)
    residual = delta - np.array([median_dx, median_dy])
    residual_m = np.hypot(residual[:, 0]*sx, residual[:, 1]*sy)
    residual_px = np.hypot(residual[:, 0], residual[:, 1])
    report = {
        'generated_at_utc': datetime.now(timezone.utc).isoformat(),
        'method': 'manual_common_landmarks_translation_only',
        'number_of_pairs': int(len(points)),
        'pixel_size_m': {'x': sx, 'y': sy},
        'median_displacement_ortho_minus_dem_pixels': {'dx': float(median_dx), 'dy': float(median_dy)},
        'median_displacement_ortho_minus_dem_meters': {'dx': float(median_dx*sx), 'dy': float(median_dy*sy)},
        'raw_rmse_pair_distance_pixels': float(np.sqrt(np.mean(raw_dist_px**2))),
        'raw_rmse_pair_distance_meters': float(np.sqrt(np.mean(raw_dist_m**2))),
        'residual_rmse_after_median_translation_pixels': float(np.sqrt(np.mean(residual_px**2))),
        'residual_rmse_after_median_translation_meters': float(np.sqrt(np.mean(residual_m**2))),
        'max_residual_after_median_translation_meters': float(np.max(residual_m)),
        'image_shape_rows_cols': list(data['shape']),
        'dem_crs': data['dem_crs'],
        'ortho_crs': data['ortho_crs'],
        'dem_transform': list(data['dem_transform']),
        'ortho_transform': list(data['ortho_transform']),
        'warnings': [
            'Resultados basados en puntos seleccionados manualmente; NO representan error absoluto respecto a un control geodésico.',
            'RMSE residual tras ajustar traslación con esos mismos puntos: NO es evaluación independiente ni precisión cartográfica.',
            'Diferencias de iluminación y el sombreado del DEM pueden sesgar las coincidencias de relieve.',
            'Se evalúa traslación. Rotación, escala o deformaciones espaciales requieren pruebas adicionales.',
            'No se corrigen ni reescriben automáticamente rásteres o metadatos.',
        ],
    }
    return report, delta, residual


def export(points, data, report, delta, residual):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    json_path = OUTPUT / 'jezero_alignment_validation.json'
    csv_path = OUTPUT / 'jezero_alignment_landmarks.csv'
    png_path = OUTPUT / 'jezero_alignment_diagnostics.png'
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    sx, sy = data['pixel_size_x_m'], data['pixel_size_y_m']
    with csv_path.open('w', newline='', encoding='utf-8') as fh:
        wr = csv.writer(fh)
        wr.writerow(['id', 'dem_col', 'dem_row', 'ortho_col', 'ortho_row', 'ortho_minus_dem_dx_px',
                     'ortho_minus_dem_dy_px', 'residual_dx_px', 'residual_dy_px', 'raw_distance_m'])
        for i, (pair, d, r) in enumerate(zip(points, delta, residual), 1):
            wr.writerow([i, *pair[0], *pair[1], *d, *r, float(np.hypot(d[0]*sx, d[1]*sy))])
    fig, axes = plt.subplots(1, 3, figsize=(17, 6), constrained_layout=True)
    axes[0].imshow(data['hill'], cmap='gray', origin='upper')
    axes[1].imshow(data['ortho'], cmap='gray', origin='upper')
    for i, pair in enumerate(points, 1):
        for ax, xy in ((axes[0], pair[0]), (axes[1], pair[1])):
            ax.plot(xy[0], xy[1], '+', ms=10, color='#ffb74d', mew=1.6)
            ax.annotate(str(i), xy, xytext=(5, -5), textcoords='offset points', color='cyan', fontsize=8)
    axes[0].set_title('DEM: puntos manuales')
    axes[1].set_title('HiRISE: puntos correspondientes')
    axes[2].axvline(0, color='gray', lw=.8)
    axes[2].axhline(0, color='gray', lw=.8)
    axes[2].scatter(delta[:, 0], delta[:, 1], color='tab:blue', label='Desplazamiento por punto')
    for i, d in enumerate(delta, 1):
        axes[2].annotate(str(i), (d[0], d[1]), xytext=(4, 4), textcoords='offset points')
    mx = report['median_displacement_ortho_minus_dem_pixels']['dx']
    my = report['median_displacement_ortho_minus_dem_pixels']['dy']
    axes[2].scatter([mx], [my], marker='x', s=130, linewidths=3, color='tab:red', label='Mediana')
    axes[2].set_xlabel('Δ columna (px)')
    axes[2].set_ylabel('Δ fila (px)')
    axes[2].set_title('Desplazamiento HiRISE − DEM')
    axes[2].legend(fontsize=8)
    axes[2].grid(alpha=.25)
    for ax in axes[:2]:
        ax.set_xlabel('Columna (px)')
        ax.set_ylabel('Fila (px)')
    fig.suptitle(f"N={len(points)} | RMSE sin corrección={report['raw_rmse_pair_distance_meters']:.2f} m | "
                 f"RMSE residual (no independiente)={report['residual_rmse_after_median_translation_meters']:.2f} m")
    fig.savefig(png_path, dpi=170, bbox_inches='tight')
    plt.close(fig)
    return json_path, csv_path, png_path


def main():
    data = read_data()
    print('=== MARS NAV / VALIDACIÓN VISUAL DE REGISTRO ===')
    print(f"DEM/HiRISE: {data['shape'][1]} × {data['shape'][0]} píxeles")
    print(f"Tamaño de píxel DEM: {data['pixel_size_x_m']:.4f} × {data['pixel_size_y_m']:.4f} m")
    print('Selecciona idealmente 10–15 referencias distintas, distribuidas en las 4 esquinas y el centro.')
    print('Usa centros de cráteres o intersecciones de bordes de relieve que puedas reconocer en AMBAS imágenes.')
    print('Clic en DEM (izquierda), luego clic en la misma ubicación de HiRISE (derecha).')
    print('Rueda del ratón: zoom preciso sobre cada imagen; R: vista completa.')
    print('Enter para terminar (mínimo 6 pares). Backspace para deshacer.')
    points = select_landmarks(data['hill'], data['ortho'])
    report, delta, residual = compute_report(points, data)
    paths = export(points, data, report, delta, residual)
    print('\n=== RESULTADOS (SIN CERTIFICACIÓN GEODÉSICA) ===')
    print(f"Pares de puntos: {report['number_of_pairs']}")
    print(f"Desplazamiento mediano (imagen HiRISE − DEM): "
          f"dx={report['median_displacement_ortho_minus_dem_pixels']['dx']:.2f} px, "
          f"dy={report['median_displacement_ortho_minus_dem_pixels']['dy']:.2f} px")
    print(f"RMSE sin corregir: {report['raw_rmse_pair_distance_meters']:.3f} m")
    print(f"Dispersión residual tras quitar desplazamiento mediano (NO independiente): "
          f"{report['residual_rmse_after_median_translation_meters']:.3f} m")
    if len(points) < RECOMMENDED_POINTS:
        print(f'ADVERTENCIA: se recomiendan >= {RECOMMENDED_POINTS} puntos distribuidos espacialmente.')
    print('Archivos generados:')
    for path in paths:
        print(f'  {path}')
    print('IMPORTANTE: esto mide correspondencias visuales, NO exactitud absoluta ni certificación de seguridad EVA.')


if __name__ == '__main__':
    main()

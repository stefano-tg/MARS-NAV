"""MARS NAV: export a *visualization-only* decimated DEM mesh for Three.js.

Usage (from project root):
    .\\.venv\\Scripts\\python.exe scripts\\export_terrain_3d.py

No georeferencing files are modified. Routing uses the original full-resolution DEM.
"""
from pathlib import Path
import json
import numpy as np
import rasterio
from rasterio.enums import Resampling

ROOT = Path(__file__).resolve().parents[1]
DEM = ROOT / 'data' / 'processed' / 'jezero_dem_2km.tif'
RISK = ROOT / 'data' / 'processed' / 'jezero_risk_map.tif'
DEST = ROOT / 'frontend' / 'public' / 'maps' / 'jezero_terrain_3d.json'
GRID = 181  # 181 x 181 vertices; full-resolution DEM remains untouched


def main():
    with rasterio.open(DEM) as ds:
        grid = ds.read(1, out_shape=(GRID, GRID), resampling=Resampling.bilinear, masked=True)
        if np.ma.is_masked(grid):
            if np.any(np.ma.getmaskarray(grid)):
                raise RuntimeError('DEM contains NoData in the 3D area; inspect before visualization')
            grid = grid.data
        grid = np.asarray(grid, dtype=np.float32)
        if not np.isfinite(grid).all():
            raise RuntimeError('DEM has non-finite elevation values')
        source_rows, source_cols = ds.height, ds.width
        pixel_width, pixel_height = abs(ds.transform.a), abs(ds.transform.e)
    with rasterio.open(RISK) as ds:
        if ds.height != source_rows or ds.width != source_cols:
            raise RuntimeError('Risk raster and DEM have different source dimensions')
        risk = ds.read(1, out_shape=(GRID, GRID), resampling=Resampling.nearest)

    obj = {
        'schema': 'marsnav.terrain.v1',
        'source': 'jezero_dem_2km.tif',
        'purpose': 'decimated 3D visualization; not intended for pathfinding',
        'rows': GRID,
        'cols': GRID,
        'sourceRows': source_rows,
        'sourceCols': source_cols,
        'pixelSizeX': round(float(pixel_width), 9),
        'pixelSizeY': round(float(pixel_height), 9),
        'minElevation': round(float(grid.min()), 3),
        'maxElevation': round(float(grid.max()), 3),
        'elevations': np.round(grid, 2).ravel().tolist(),
        'riskClasses': risk.astype(np.uint8).ravel().tolist(),
    }
    DEST.parent.mkdir(parents=True, exist_ok=True)
    DEST.write_text(json.dumps(obj, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'EXPORTACIÓN 3D COMPLETADA: {DEST}')
    print(f'Malla: {GRID} x {GRID}; DEM original: {source_rows} x {source_cols}')
    print(f'Altitud: {obj["minElevation"]} a {obj["maxElevation"]} m')
    print('ATENCIÓN: visualización decimada, registro orto HiRISE provisional.')


if __name__ == '__main__':
    main()

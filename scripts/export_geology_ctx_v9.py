"""MARS NAV V9 - Export USGS SIM3464 geological polygons into local OpenLayers pixel coordinates.

Run at project root:
    .venv\\Scripts\\python.exe scripts\\export_geology_ctx_v9.py

Requires: pip install pyogrio geopandas shapely pyproj rasterio

No automatic correction of the HiRISE orthophoto or modification of source GIS files.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pyogrio
import rasterio
from pyproj import Proj
from shapely.geometry import box, mapping
from shapely.ops import transform

ROOT = Path(__file__).resolve().parents[1]
DEM = ROOT / 'data/processed/jezero_regional/jezero_ctx_dem_route_100m.tif'
GDB = ROOT / 'data/raw/usgs_sim3464/sim3464_JezeroNili_FINAL/Geodatabase/Nili.gdb'
OUT = ROOT / 'frontend/public/maps/jezero_geology_ctx_v9.geojson'
REPORT = ROOT / 'data/validation/jezero_geology_ctx_v9.json'
LAYER = 'GeoUnits_v1'


def main():
    if not DEM.is_file():
        raise FileNotFoundError(f'DEM not found: {DEM}')
    if not GDB.is_dir():
        raise FileNotFoundError(f'USGS geodatabase not found: {GDB}')

    with rasterio.open(DEM) as ds:
        if ds.crs is None:
            raise RuntimeError('DEM has no CRS: cannot transform geology')
        dem_proj = Proj(ds.crs.to_wkt())
        bounds = ds.bounds
        width, height = ds.width, ds.height
        t = ds.transform
        if abs(t.b) > 1e-12 or abs(t.d) > 1e-12:
            raise RuntimeError('Rotated DEM affine transform is not supported')
        extent_local = box(bounds.left, bounds.bottom, bounds.right, bounds.top)

    info = pyogrio.read_info(GDB, layer=LAYER)
    if not info.get('crs'):
        raise RuntimeError('GeoUnits_v1 lacks CRS')
    source_proj = Proj(info['crs'])

    # This is NOT an Earth datum transformation. We inverse-project source
    # Mars Transverse Mercator to planetocentric lon/lat and forward-project
    # into the DEM's own Mars equirectangular coordinate model. Each original
    # planetary sphere/radius stays bound to its projection definition.
    def source_to_dem(x, y, z=None):
        lon, lat = source_proj(x, y, inverse=True)
        xx, yy = dem_proj(lon, lat)
        return (xx, yy) if z is None else (xx, yy, z)

    # Calculate conservative query envelope IN THE SOURCE PROJECTION.
    # Sample every DEM boundary because projected edges need not remain straight.
    projected = []
    for u in np.linspace(0, 1, 31):
        for east, north in (
            (bounds.left + u * (bounds.right - bounds.left), bounds.bottom),
            (bounds.left + u * (bounds.right - bounds.left), bounds.top),
            (bounds.left, bounds.bottom + u * (bounds.top - bounds.bottom)),
            (bounds.right, bounds.bottom + u * (bounds.top - bounds.bottom)),
        ):
            lon, lat = dem_proj(east, north, inverse=True)
            sx, sy = source_proj(lon, lat)
            projected.append((float(sx), float(sy)))
    xs, ys = zip(*projected)
    pad = 300  # meters; spatial query only, final clip is exact
    bbox_source = (min(xs)-pad, min(ys)-pad, max(xs)+pad, max(ys)+pad)

    print('Inspecting geological units from', GDB)
    gdf = pyogrio.read_dataframe(GDB, layer=LAYER, bbox=bbox_source,
                                columns=['unit', 'name', 'symbol', 'Color_ID'])
    print('Candidate source features:', len(gdf))

    def dem_to_pixels(x, y, z=None):
        col = (np.asarray(x) - t.c) / t.a
        # OpenLayers image-style coordinates: y increases toward top.
        row_up = (np.asarray(y) - t.f) / t.e
        out_y = height - row_up
        return (col, out_y) if z is None else (col, out_y, z)

    features = []
    counts = {}
    processed = 0
    for _, row in gdf.iterrows():
        geom = row.geometry
        if geom is None or geom.is_empty:
            continue
        try:
            projected_geom = transform(source_to_dem, geom)
            if not projected_geom.is_valid:
                projected_geom = projected_geom.buffer(0)
            intersection = projected_geom.intersection(extent_local)
            if intersection.is_empty:
                continue
            if not intersection.is_valid:
                intersection = intersection.buffer(0)
            # Reduce payload while keeping topology at >= pixel-scale precision.
            intersection = intersection.simplify(4.0, preserve_topology=True)
            if intersection.is_empty:
                continue
            pixel_geom = transform(dem_to_pixels, intersection)
            if pixel_geom.geom_type not in ('Polygon', 'MultiPolygon'):
                continue
            props = {}
            for key in ('unit', 'name', 'symbol', 'Color_ID'):
                val = row.get(key)
                if val is None or (isinstance(val, (float, np.floating)) and not np.isfinite(val)):
                    props[key] = None
                else:
                    props[key] = str(val)
            props['area_m2_approx'] = round(float(intersection.area), 1)
            features.append({'type':'Feature','properties':props,'geometry':mapping(pixel_geom)})
            label = props['symbol'] or props['unit'] or '(unknown)'
            counts[label] = counts.get(label, 0) + 1
            processed += 1
        except Exception as exc:
            raise RuntimeError(f'Failed to transform feature at source row {_}: {exc}') from exc

    report = {
        'generated_at_utc': datetime.now(timezone.utc).isoformat(),
        'source': 'USGS SIM3464 Sun and Stack (2020)',
        'source_dataset': str(GDB), 'layer': LAYER,
        'source_query_features': len(gdf),
        'intersecting_polygon_features': len(features),
        'unit_symbols_counts': counts,
        'dem_grid_rows': height, 'dem_grid_cols': width,
        'dem_bbox_projected_m': list(bounds),
        'query_bbox_usgs_projected_m': list(bbox_source),
        'geometry_coordinate_system': 'MARS-NAV pixel plane: [col, rows-row], matching OpenLayers extent',
        'crs_method': 'Inverse USGS Mars TM to lon/lat, forward DEM Mars equirectangular; each CRS retains its sphere radius',
        'accuracy_warning': 'Geological mapping scale 1:75,000; not sub-meter geological boundaries or EVA risk.',
        'raster_ortho_alignment': 'provisional; not validated by this operation',
        'data_rewritten': False,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    if features:
        collection = {'type':'FeatureCollection', 'name':'USGS SIM3464 Jezero clipped geology',
                      'properties': {'coordinate_system': 'MARS-PIXEL', 'source':'USGS SIM3464'},
                      'features':features}
        OUT.write_text(json.dumps(collection, ensure_ascii=False, separators=(',',':')), encoding='utf-8')
        print('Geology GeoJSON:', OUT)
    else:
        print('No geological units intersect this DEM window. GeoJSON was NOT overwritten.')
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Report:', REPORT)
    print('Intersecting features:', len(features))
    print('Symbols:', counts)

if __name__ == '__main__':
    main()

"""MARS NAV Step 24: audit spatial overlap and catalog USGS SIM3464 files.
Run from MARS-NAV project root. Requires rasterio, pyproj; optional pyogrio.
No changes to existing datasets, routes, or metadata.
"""
from __future__ import annotations
import json
import math
import os
from pathlib import Path
from datetime import datetime, timezone
import rasterio
from pyproj import Proj

ROOT = Path(__file__).resolve().parents[1]
DEM = ROOT / 'data/processed/jezero_dem_2km.tif'
USGS = ROOT / 'data/raw/usgs_sim3464'
OUT = ROOT / 'data/validation/usgs_sim3464_audit.json'
USGS_EXTENT_LONLAT = [76.8, 17.7, 77.8, 18.7]  # west, south, east, north
SOURCE = 'https://doi.org/10.3133/sim3464'


def safe_value(value):
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    return str(value)


def main():
    if not DEM.exists():
        raise SystemExit(f'DEM no encontrado: {DEM}')
    with rasterio.open(DEM) as src:
        if src.crs is None:
            raise SystemExit('DEM sin CRS: detener; no asumir coordenadas.')
        proj = Proj(src.crs.to_wkt())
        b = src.bounds
        projected_corners = [(b.left,b.bottom),(b.right,b.bottom),(b.right,b.top),(b.left,b.top)]
        geog = []
        for x,y in projected_corners:
            lon,lat = proj(x,y,inverse=True)
            if not (math.isfinite(lon) and math.isfinite(lat)):
                raise SystemExit('Transformación planetaria inválida.')
            geog.append({'lon_east_deg':lon,'lat_deg':lat})
        west=min(p['lon_east_deg'] for p in geog)
        east=max(p['lon_east_deg'] for p in geog)
        south=min(p['lat_deg'] for p in geog)
        north=max(p['lat_deg'] for p in geog)
        u_w,u_s,u_e,u_n=USGS_EXTENT_LONLAT
        bbox_intersects = west<=u_e and east>=u_w and south<=u_n and north>=u_s
        result = {
            'generated_utc': datetime.now(timezone.utc).isoformat(),
            'source':SOURCE,
            'product':'USGS SIM 3464 Sun and Stack (2020)',
            'dem_path':str(DEM),
            'dem_crs_wkt':src.crs.to_wkt(),
            'dem_shape':[src.height,src.width],
            'dem_pixel_size_m':[abs(src.transform.a),abs(src.transform.e)],
            'dem_local_bounds_projected_m':[b.left,b.bottom,b.right,b.top],
            'dem_geographic_corners':geog,
            'dem_geographic_bbox':[west,south,east,north],
            'published_usgs_map_bbox':[u_w,u_s,u_e,u_n],
            'intersects_published_bbox':bbox_intersects,
            'actual_polygon_overlap_verified':False,
            'reprojection_required':True,
            'found_gis_data':[],
            'notes':['Solapamiento de rectángulos no demuestra presencia de polígonos geológicos.',
                     'SIM3464 puede usar radio Mars_2000_Sphere=3396190 y Transverse Mercator; DEM usa otra definición planetaria.',
                     'Nunca convertir raster marciano con EPSG:4326 terrestre.',
                     'Ningún raster o ruta se modifica con este auditor.']
        }

    if USGS.exists():
        for p in USGS.rglob('*'):
            if p.is_dir() and p.suffix.lower()=='.gdb':
                result['found_gis_data'].append({'path':str(p.relative_to(ROOT)),'format':'ESRI FileGDB directory'})
            elif p.is_file() and p.suffix.lower() in ('.shp','.gpkg','.geojson','.json'):
                if '.gdb' not in [part[-4:].lower() for part in p.parts]:
                    result['found_gis_data'].append({'path':str(p.relative_to(ROOT)),'format':p.suffix.lower()})

    try:
        import pyogrio
        catalog=[]
        for entry in result['found_gis_data']:
            path=ROOT/entry['path']
            try:
                for name, kind in pyogrio.list_layers(path):
                    info=pyogrio.read_info(path,layer=name)
                    catalog.append({'dataset':entry['path'],'layer':name,'geometry_type':str(kind),
                                    'crs':safe_value(info.get('crs')),'features':safe_value(info.get('features')),
                                    'fields':[str(s) for s in info.get('fields',[])]})
            except Exception as e:
                catalog.append({'dataset':entry['path'],'error':str(e)})
        result['layers']=catalog
        result['pyogrio_available']=True
    except ImportError:
        result['pyogrio_available']=False
        result['notes'].append('Instalar pyogrio para identificar capas: pip install pyogrio')
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    print('=== MARS NAV | AUDITORÍA GEOLOGÍA USGS ===')
    print('Cobertura DEM (lon E, lat):',*[round(v,6) for v in result['dem_geographic_bbox']])
    print('Intersección con cobertura publicada SIM3464:', 'SÍ' if bbox_intersects else 'NO')
    print('Datos GIS encontrados:',len(result['found_gis_data']))
    print('Capas detectadas:',len(result.get('layers',[])))
    print('Informe:',OUT)
    if not bbox_intersects:
        print('ALERTA: No continuar con superposición cartográfica hasta revisar la georreferenciación.')
    if not result['found_gis_data']:
        print('Descarga y extrae sim3464_database.zip en:',USGS)
    print('No se ha aplicado ninguna transformación ni modificación a las capas existentes.')

if __name__=='__main__':
    main()

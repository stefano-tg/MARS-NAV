"""MARS NAV V7 - prepare a larger local HiRISE area without touching V6.

Run from MARS-NAV root:
  .\.venv\Scripts\python.exe scripts\prepare_large_area.py --size-km 5

Output is a new 5x5 km DEM and map preview, plus a scientific coverage report.
Does NOT alter the existing 2 km files, routing API or risk model.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import numpy as np
import rasterio
from rasterio.windows import Window
from rasterio.enums import Resampling
from rasterio.transform import array_bounds
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data/raw/DTEEC_048842_1985_048908_1985_U01.IMG'
REFERENCE = ROOT / 'data/processed/jezero_dem_2km.tif'
OUT = ROOT / 'data/processed'
PUBLIC = ROOT / 'frontend/public/maps'
VALIDATION = ROOT / 'data/validation'

def stretch_to_png(data, mask, path):
    vals = data[mask]
    lo, hi = np.percentile(vals, [2, 98])
    if hi <= lo: hi = lo + 1
    scaled = np.clip((data - lo) / (hi - lo), 0, 1)
    rgba = np.stack([scaled*255]*3+[mask.astype(float)*255], axis=-1).astype('uint8')
    Image.fromarray(rgba, 'RGBA').save(path)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--size-km',type=float,default=5.0,help='Side length of square crop')
    p.add_argument('--preview-px',type=int,default=1600)
    p.add_argument('--min-coverage',type=float,default=0.9)
    a=p.parse_args()
    if a.size_km<=0 or not 0<a.min_coverage<=1: raise SystemExit('Invalid size or min-coverage')
    for f in (SOURCE, REFERENCE):
        if not f.exists(): raise SystemExit(f'Missing: {f}')
    OUT.mkdir(parents=True,exist_ok=True);PUBLIC.mkdir(parents=True,exist_ok=True);VALIDATION.mkdir(parents=True,exist_ok=True)
    with rasterio.open(REFERENCE) as small, rasterio.open(SOURCE) as src:
        if src.crs != small.crs:
            raise SystemExit('CRS differs between source and cropped DEM: do not cut without validated transform.')
        if not np.allclose((src.transform.a,src.transform.e),(small.transform.a,small.transform.e),rtol=0,atol=1e-5):
            raise SystemExit('Pixel resolution differs. Check alignment before cropping.')
        x=(small.bounds.left+small.bounds.right)/2
        y=(small.bounds.bottom+small.bounds.top)/2
        col,row=(~src.transform)*(x,y)
        size_m=a.size_km*1000
        ncols=round(size_m/abs(src.transform.a)); nrows=round(size_m/abs(src.transform.e))
        c0=int(round(col-ncols/2));r0=int(round(row-nrows/2))
        if c0<0 or r0<0 or c0+ncols>src.width or r0+nrows>src.height:
            raise SystemExit('Requested area exceeds bounds of source. Use smaller --size-km.')
        win=Window(c0,r0,ncols,nrows)
        data=src.read(1,window=win,masked=True).astype('float32')
        values=data.filled(np.nan)
        nodata=src.nodata
        valid=np.isfinite(values) & (values > -1e30)
        coverage=float(valid.mean())
        print(f'Crop: {ncols} x {nrows} px; valid DEM coverage: {coverage*100:.2f}%')
        if coverage < a.min_coverage:
            raise SystemExit(f'Coverage {coverage:.2%} is below threshold {a.min_coverage:.0%}; try smaller size or another region.')
        name=f'jezero_dem_{int(a.size_km)}km_v7'
        raster_path=OUT/f'{name}.tif'
        profile=src.profile.copy();profile.update(driver='GTiff',width=ncols,height=nrows,count=1,dtype='float32',transform=src.window_transform(win),compress='deflate',tiled=True,nodata=-3.4028235e38)
        # Configuración correcta para GeoTIFF en bloques.
        # GDAL exige dimensiones de bloque múltiplos de 16.

        profile.update(
            driver="GTiff",
            tiled=True,
            blockxsize=256,
            blockysize=256,
            compress="deflate",
            BIGTIFF="IF_SAFER",
        )
        with rasterio.open(raster_path,'w',**profile) as dst:
            dst.write(np.where(valid,values,-3.4028235e38).astype('float32'),1)
            dst.write_mask((valid*255).astype('uint8'))
        # Preview resampling from the cropped GeoTIFF, avoiding full-size PNG downloads
        preview_path=PUBLIC/f'{name}_preview.png'
        with rasterio.open(raster_path) as ds:
            scale=min(1,a.preview_px/max(ds.width,ds.height))
            new_w=max(1,round(ds.width*scale));new_h=max(1,round(ds.height*scale))
            preview=ds.read(1,out_shape=(new_h,new_w),resampling=Resampling.bilinear,masked=True).astype('float32')
            arr=preview.filled(np.nan);m=np.isfinite(arr)&(arr>-1e30)
            stretch_to_png(arr,m,preview_path)
        report={'source':str(SOURCE),'reference_center':str(REFERENCE),'new_dem':str(raster_path),'preview':str(preview_path),'rows':nrows,'cols':ncols,'pixel_size_m':[abs(src.transform.a),abs(src.transform.e)],'valid_coverage_fraction':coverage,'bounds_m':list(array_bounds(nrows,ncols,src.window_transform(win))),'warning':'This export does not produce a registered larger orthoimage or a validated larger risk map. The current A* API still uses 2-km arrays. Do not use preview image as evidence of route safety.'}
        report_path=VALIDATION/f'{name}_report.json'
        report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(f'DEM: {raster_path}\nPreview: {preview_path}\nReport: {report_path}')
if __name__=='__main__':main()

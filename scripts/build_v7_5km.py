"""Create an independent 5-km planning grid (8-m class) and scientific previews.
Does NOT touch 2-km routing or claim the hillshade is a registered HiRISE orthoimage.
"""
from pathlib import Path
import json
import numpy as np
import rasterio
from rasterio.enums import Resampling
from scipy.ndimage import gaussian_filter
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'data/processed/jezero_dem_5km_v7.tif'
OUT = ROOT / 'data/processed'
MAPS = ROOT / 'frontend/public/maps'
REPORT = ROOT / 'data/validation/v7_5km_build.json'


def main():
    if not SRC.exists():
        raise SystemExit('Falta data/processed/jezero_dem_5km_v7.tif')
    OUT.mkdir(parents=True, exist_ok=True)
    MAPS.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(SRC) as src:
        # 8 source pixels per planning cell; memory bounded for A*.
        h = int(np.ceil(src.height / 8))
        w = int(np.ceil(src.width / 8))
        dem = src.read(1, out_shape=(h,w), resampling=Resampling.average, masked=True)
        # Average resampling can produce a value in partly missing cells;
        # explicitly read downsampled validity and reject low-coverage blocks.
        valid_native = src.read_masks(1, out_shape=(h,w), resampling=Resampling.average).astype(np.float32) / 255
        z = dem.filled(np.nan).astype('float32')
        valid = np.isfinite(z) & (valid_native >= 0.95)
        z[~valid] = np.nan
        transform = src.transform * src.transform.scale(src.width/w, src.height/h)
        crs = src.crs
        resx,resy = abs(transform.a),abs(transform.e)
    # Estimate slopes on a lightly smoothed DEM (not an EVA hazard model).
    fill = np.where(valid,z,0.0)
    smooth_num = gaussian_filter(fill,1.25)
    smooth_den = gaussian_filter(valid.astype('float32'),1.25)
    smooth = np.divide(smooth_num,smooth_den,out=np.full_like(smooth_num,np.nan),where=smooth_den>0.35)
    gy,gx = np.gradient(smooth,resy,resx)
    degrees = np.rad2deg(np.arctan(np.hypot(gx,gy)))
    risk = np.zeros((h,w),dtype='uint8')
    risk[valid & (degrees<=5)] = 1
    risk[valid & (degrees>5) & (degrees<=10)] = 2
    risk[valid & (degrees>10) & (degrees<=15)] = 3
    risk[valid & (degrees>15)] = 4
    # Limit sensitivity to invalid neighbors; do not create traversable holes.
    risk[~valid | ~np.isfinite(degrees)] = 0
    profile = dict(driver='GTiff',height=h,width=w,count=1,crs=crs,transform=transform,tiled=True,blockxsize=256,blockysize=256,compress='deflate')
    with rasterio.open(OUT/'jezero_dem_5km_route_v7.tif','w',**profile,dtype='float32',nodata=-9999.0) as dst:
        dst.write(np.where(valid,z,-9999.0).astype('float32'),1)
    with rasterio.open(OUT/'jezero_risk_5km_route_v7.tif','w',**profile,dtype='uint8',nodata=0) as dst:
        dst.write(risk,1)
    # Color-coded risk overlay; alpha 0 in NoData.
    palette=np.array([[0,0,0,0],[30,149,105,150],[231,192,76,175],[230,115,53,185],[194,48,62,215]],dtype='uint8')
    Image.fromarray(palette[risk],'RGBA').save(MAPS/'jezero_risk_5km_v7.png')
    # Genuine topographic shaded relief (NOT a HiRISE photo). Higher quality background.
    lower,upper=np.nanpercentile(z,[2,98])
    normalized=np.clip((np.where(valid,z,lower)-lower)/(upper-lower),0,1)
    shade=(0.4+0.6*np.clip(0.7-(0.45*gx+0.55*gy)/0.45,0,1))
    intensity=np.clip((0.18+0.82*normalized)*shade,0,1)
    base=np.stack([0.46+0.43*intensity,0.37+0.47*intensity,0.28+0.49*intensity],axis=-1)
    rgb=np.uint8(np.nan_to_num(np.clip(base,0,1),nan=0.0)*255)
    rgba=np.concatenate([rgb,np.where(valid,255,0).astype('uint8')[...,None]],axis=-1)
    Image.fromarray(rgba,'RGBA').save(MAPS/'jezero_hillshade_5km_v7.png')
    stats={str(i):int((risk==i).sum()) for i in range(5)}
    report={'source':str(SRC),'grid_rows':h,'grid_cols':w,'cell_resolution_m':[resx,resy],
            'source_resolution_m':1.0096633268711,'valid_cells_percent':round(100*float(valid.mean()),3),
            'risk_counts':stats,'risk_thresholds_degrees':'1 <=5; 2 >5..10; 3 >10..15; 4 >15; 0 invalid',
            'display_background':'hillshade from DEM, NOT HiRISE orthophoto',
            'warning':'Experimental slope-only hazard classes. Route resolution ~8 m; not for real EVA.'}
    REPORT.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print(json.dumps(report,indent=2,ensure_ascii=False))
if __name__=='__main__':main()

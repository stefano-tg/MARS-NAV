"""MARS NAV V9: CTX regional planning products, no source data modifications.
Run from project root: .venv\\Scripts\\python.exe scripts\\build_v9_ctx.py
"""
from pathlib import Path
import json, math
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import from_bounds
from rasterio.warp import reproject
from scipy.ndimage import gaussian_filter
from PIL import Image
from pyproj import CRS

ROOT=Path(__file__).resolve().parents[1]
DEM=ROOT/'data/raw/jezero_ctx/M20_JezeroCrater_CTXDEM_20m.tif'
ORTHO=ROOT/'data/raw/jezero_ctx/M20_JezeroCrater_CTXortho_mosaic_5m.tif'
DATA=ROOT/'data/processed/jezero_regional'
MAPS=ROOT/'frontend/public/maps'
VALID=ROOT/'data/validation'
NODATA=-9999.0

def require_mars_equivalent(a,b):
    # Both datasets should have exactly the same local Mars projected coordinate axes.
    pa=CRS.from_wkt(a.to_wkt()).to_dict();pb=CRS.from_wkt(b.to_wkt()).to_dict()
    keys=('proj','lat_ts','lon_0','x_0','y_0','a','b','R')
    diff={k:(pa.get(k),pb.get(k)) for k in keys if not (pa.get(k)==pb.get(k) or (isinstance(pa.get(k),(float,int)) and isinstance(pb.get(k),(float,int)) and abs(pa[k]-pb[k])<1e-6))}
    if diff: raise RuntimeError('CTX DEM y orto tienen proyecciones marcianas distintas: '+repr(diff))
    if pa.get('proj')!='eqc': raise RuntimeError('Se esperaba proyeccion marciana equirectangular')
    print('Planetary projection validated:',{k:pa.get(k) for k in keys})

def write_raster(path,data,crs,transform,dtype,nodata):
    profile=dict(driver='GTiff',height=data.shape[0],width=data.shape[1],count=1,dtype=dtype,
                 crs=crs,transform=transform,nodata=nodata,compress='deflate',tiled=True,blockxsize=256,blockysize=256)
    with rasterio.open(path,'w',**profile) as dst: dst.write(data.astype(dtype),1)

def main():
    if not DEM.exists() or not ORTHO.exists(): raise SystemExit('Falta CTX DEM u orto en data/raw/jezero_ctx')
    for folder in (DATA,MAPS,VALID):folder.mkdir(parents=True,exist_ok=True)
    with rasterio.open(DEM) as ds, rasterio.open(ORTHO) as im:
        if ds.crs is None or im.crs is None:raise RuntimeError('GeoTIFF sin proyeccion')
        require_mars_equivalent(ds.crs,im.crs)
        native=(ds.width,ds.height)
        # 100 m planning grid from 20 m source; exact bounds retained.
        w=math.ceil(ds.width/5);h=math.ceil(ds.height/5)
        z=ds.read(1,out_shape=(h,w),masked=True,resampling=Resampling.average).filled(np.nan).astype('float32')
        cov=ds.read_masks(1,out_shape=(h,w),resampling=Resampling.average).astype('float32')/255.0
        valid=np.isfinite(z)&(cov>=.95)&(z>-100000)
        z[~valid]=np.nan
        t=ds.transform*ds.transform.scale(ds.width/w,ds.height/h)
        resx,resy=abs(t.a),abs(t.e)
        fill=np.where(valid,z,0)
        smooth_num=gaussian_filter(fill,1.0)
        smooth_den=gaussian_filter(valid.astype('float32'),1.0)
        smooth=np.divide(smooth_num,smooth_den,out=np.full_like(smooth_num,np.nan),where=smooth_den>0.5)
        gy,gx=np.gradient(smooth,resy,resx)
        slope=np.rad2deg(np.arctan(np.hypot(gx,gy)))
        risk=np.zeros((h,w),dtype='uint8')
        ok=valid&np.isfinite(slope)
        risk[ok&(slope<=5)]=1;risk[ok&(slope>5)&(slope<=10)]=2
        risk[ok&(slope>10)&(slope<=15)]=3;risk[ok&(slope>15)]=4
        write_raster(DATA/'jezero_ctx_dem_route_100m.tif',np.where(valid,z,NODATA),ds.crs,t,'float32',NODATA)
        write_raster(DATA/'jezero_ctx_risk_route_100m.tif',risk,ds.crs,t,'uint8',0)
        # Risk overlay exactly matches route grid dimensions.
        colors=np.array([[0,0,0,0],[20,154,114,138],[244,196,60,185],[237,123,55,195],[200,55,78,220]],dtype='uint8')
        Image.fromarray(colors[risk],'RGBA').save(MAPS/'jezero_ctx_risk_v9.png')
        # CTX orthophoto resampled to complete DEM extent (~60m display pixels).
        display_w=1536;display_h=round(display_w*ds.height*abs(ds.res[1])/(ds.width*abs(ds.res[0])))
        display_t=from_bounds(*ds.bounds,display_w,display_h)
        pix=np.zeros((display_h,display_w),dtype='float32')
        # Both rasters use identical Mars eqc coordinates. Preserve numeric coordinate space.
        reproject(source=rasterio.band(im,1),destination=pix,src_transform=im.transform,
                  src_crs=ds.crs,dst_transform=display_t,dst_crs=ds.crs,
                  dst_nodata=0,resampling=Resampling.bilinear,init_dest_nodata=True)
        # Brightness percentile stretch, edge pixels outside orthophoto remain transparent.
        xs=ds.bounds.left+(np.arange(display_w)+.5)*(ds.bounds.right-ds.bounds.left)/display_w
        ys=ds.bounds.top-(np.arange(display_h)+.5)*(ds.bounds.top-ds.bounds.bottom)/display_h
        in_extent=(xs[None,:]>=im.bounds.left)&(xs[None,:]<=im.bounds.right)&(ys[:,None]>=im.bounds.bottom)&(ys[:,None]<=im.bounds.top)
        usable=in_extent & np.isfinite(pix)
        lo,hi=np.percentile(pix[usable],[2,98]) if np.any(usable) else (0.,1.)
        if hi<=lo:hi=lo+1
        gray=(255*np.clip((pix-lo)/(hi-lo),0,1)).astype('uint8')
        rgba=np.empty((display_h,display_w,4),dtype='uint8')
        rgba[:,:,0]=gray;rgba[:,:,1]=gray;rgba[:,:,2]=gray;rgba[:,:,3]=np.where(usable,255,0).astype('uint8')
        Image.fromarray(rgba,'RGBA').save(MAPS/'jezero_ctx_ortho_v9.png',optimize=True)
        # 3D regional mesh downsampled from 100-m route DEM, no fake high-res geometry.
        H=181;W=max(141,round(H*w/h));ri=np.linspace(0,h-1,H).round().astype(int);ci=np.linspace(0,w-1,W).round().astype(int)
        zz=z[np.ix_(ri,ci)];rr=risk[np.ix_(ri,ci)]
        finite=np.isfinite(zz);floor=float(np.nanmin(z));zz=np.where(finite,zz,floor)
        mesh={'schema':'marsnav.terrain.v8','rows':H,'cols':W,'sourceRows':h,'sourceCols':w,
              'pixelSizeX':resx,'pixelSizeY':resy,'minElevation':round(float(np.nanmin(z)),2),
              'maxElevation':round(float(np.nanmax(z)),2),
              'elevations':np.round(zz.reshape(-1),2).tolist(),
              'riskClasses':rr.reshape(-1).astype(int).tolist(),
              'note':'Regional CTX DEM, mesh resampled from 100m cells; not obstacle-level navigation'}
        (MAPS/'jezero_ctx_terrain_v9.json').write_text(json.dumps(mesh,separators=(',',':')),'utf8')
        info={'name':'MARS NAV V9 Jezero CTX regional','source_dem':str(DEM),'source_ortho':str(ORTHO),
              'native_dem':list(native),'native_dem_resolution_m':list(ds.res),'native_ortho_resolution_m':list(im.res),
              'planetary_crs':ds.crs.to_wkt(), 'source_dem_bounds_m':list(ds.bounds),'ortho_bounds_m':list(im.bounds),
              'route_grid':{'rows':h,'cols':w,'resolution_m':[resx,resy], 'valid_fraction':float(valid.mean()),
              'risk_counts':{str(i):int((risk==i).sum()) for i in range(5)}},
              'orthophoto_preview_pixels':[display_w,display_h],
              'orthophoto_status':'Reprojected/resampled into same planetary projected numeric grid; requires visual feature check',
              'routing_warning':'~100m slope grid cannot identify boulders, sand and narrow obstacles; not validated for rover/EVA driving',
              'geology_warning':'USGS SIM3464 must be exported separately using regional DEM'}
        (VALID/'jezero_ctx_v9_report.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),'utf8')
        print(json.dumps({k:v for k,v in info.items() if k!='planetary_crs'},ensure_ascii=False,indent=2))

if __name__=='__main__':main()

"""Build visual assets from provided HiRISE DEM; no imagery alignment claimed."""
import json
from pathlib import Path
import numpy as np
import rasterio
from rasterio.enums import Resampling
from scipy.ndimage import gaussian_filter
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'data/processed/jezero_dem_5km_v7.tif'
ROUTE=ROOT/'data/processed/jezero_dem_5km_route_v7.tif'
RISK=ROOT/'data/processed/jezero_risk_5km_route_v7.tif'
MAPS=ROOT/'frontend/public/maps'; MAPS.mkdir(parents=True,exist_ok=True)
def main():
 with rasterio.open(SRC) as src:
  h=w=1280
  m=src.read(1,out_shape=(h,w),resampling=Resampling.average,masked=True)
  valid=src.read_masks(1,out_shape=(h,w),resampling=Resampling.average)>245
  z=m.filled(np.nan).astype('float32')
  valid=valid&np.isfinite(z)
  z[~valid]=np.nan
  res=abs(src.bounds.right-src.bounds.left)/w
 s=gaussian_filter(np.where(valid,z,np.nanmedian(z)),1.1)
 gy,gx=np.gradient(s,res,res)
 # Terrain normals, sun in NW: physical shaded relief, no simulated photography
 nx=-gx;ny=-gy;nz=np.ones_like(gx)
 norm=np.sqrt(nx*nx+ny*ny+nz*nz)
 lit=np.clip((nx*(-0.44)+ny*(-0.42)+nz*0.8)/norm,0,1)
 lo,hi=np.nanpercentile(z,[3,97]); t=np.clip((z-lo)/(hi-lo),0,1);t=np.nan_to_num(t,nan=0.5)
 # Rock/sand palette from subdued charcoal to warm terrain
 colors=np.array([[27,40,45],[53,72,71],[95,107,91],[150,139,109],[196,169,131],[224,195,155]],dtype='float32')
 stages=t*(len(colors)-1);j=np.minimum(np.floor(stages).astype('int32'),len(colors)-2);alpha=stages-j
 rgb=colors[j]*(1-alpha[...,None])+colors[j+1]*alpha[...,None]
 shade=0.53+0.72*lit
 rgb=np.clip(rgb*shade[...,None],0,255).astype('uint8')
 rgba=np.dstack([rgb,np.where(valid,255,0).astype('uint8')])
 Image.fromarray(rgba,'RGBA').save(MAPS/'jezero_relief_5km_v8.png',optimize=True)
 with rasterio.open(ROUTE) as ds:
  dz=ds.read(1,masked=True).filled(np.nan).astype('float32');rows,cols=ds.height,ds.width
 with rasterio.open(RISK) as ds:risk=ds.read(1)
 H=W=181
 ri=np.linspace(0,rows-1,H).round().astype(int);ci=np.linspace(0,cols-1,W).round().astype(int)
 sample=dz[np.ix_(ri,ci)];rs=risk[np.ix_(ri,ci)]
 finite=np.isfinite(sample);fill=float(np.nanmin(sample));sample=np.where(finite,sample,fill)
 out={'schema':'marsnav.terrain.v8','rows':H,'cols':W,'sourceRows':rows,'sourceCols':cols,'pixelSizeX':5000/cols,'pixelSizeY':5000/rows,
      'minElevation':round(float(np.nanmin(sample)),2),'maxElevation':round(float(np.nanmax(sample)),2),
      'elevations':np.round(sample.flatten(),2).tolist(),'riskClasses':rs.flatten().astype(int).tolist(),
      'note':'Resampled DEM visualization only; not obstacle clearance or verified orthophoto'}
 (MAPS/'jezero_terrain_5km_v8.json').write_text(json.dumps(out,separators=(',',':')),encoding='utf8')
 print('generated relief + 3D mesh',rows,cols,'mesh',H,W)
if __name__=='__main__':main()

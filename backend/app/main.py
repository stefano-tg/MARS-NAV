"""MARS NAV local prototype API. Pixel-grid coordinates, not geographic lat/lon."""
from functools import lru_cache
from pathlib import Path
import numpy as np
import rasterio
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from backend.app.routing.engine import compare_profiles

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'data' / 'processed'
DEM_PATH = DATA / 'jezero_dem_2km.tif'
RISK_PATH = DATA / 'jezero_risk_map.tif'
IMAGE_PATH = DATA / 'jezero_risk_clean.png'
app = FastAPI(title='MARS NAV API', version='0.2.0')
app.add_middleware(
    CORSMiddleware,
    allow_origins=['http://localhost:5173','http://127.0.0.1:5173'],
    allow_credentials=False, allow_methods=['GET','POST'], allow_headers=['*'],
)

class RouteRequest(BaseModel):
    start_row: int = Field(ge=0)
    start_col: int = Field(ge=0)
    goal_row: int = Field(ge=0)
    goal_col: int = Field(ge=0)

@lru_cache(maxsize=1)
def load_rasters():
    if not DEM_PATH.exists() or not RISK_PATH.exists():
        raise FileNotFoundError('Faltan jezero_dem_2km.tif o jezero_risk_map.tif')
    with rasterio.open(DEM_PATH) as d, rasterio.open(RISK_PATH) as r:
        if d.shape != r.shape or not d.transform.almost_equals(r.transform) or d.crs != r.crs:
            raise ValueError('DEM y riesgo no estan alineados')
        if abs(d.transform.b)>1e-10 or abs(d.transform.d)>1e-10:
            raise ValueError('El prototipo requiere raster sin rotacion')
        dem = d.read(1, masked=True).filled(np.nan).astype(np.float32)
        risk = r.read(1)
        return {'dem':dem,'risk':risk,'xres':abs(d.res[0]),'yres':abs(d.res[1]),
                'rows':d.height,'cols':d.width,'bounds':tuple(d.bounds)}

@app.get('/health')
def health():
    return {'status':'ok','service':'mars-nav-api'}

@app.get('/map/meta')
def map_meta():
    try: data=load_rasters()
    except (FileNotFoundError, ValueError) as e: raise HTTPException(503, str(e))
    return {'rows':data['rows'],'cols':data['cols'],
            'pixel_size_m':data['xres'],'pixel_size_y_m':data['yres'],
            'coordinate_system':'raster-pixel-grid','bounds':dict(zip(['left','bottom','right','top'],data['bounds']))}

@app.get('/map/risk.png')
def map_image():
    if not IMAGE_PATH.is_file():
        raise HTTPException(503,'Genera la imagen con python scripts\\export_web_map.py')
    return FileResponse(IMAGE_PATH,media_type='image/png')

@app.post('/routes/compare')
def compare(req: RouteRequest):
    try: data=load_rasters()
    except (FileNotFoundError, ValueError) as e: raise HTTPException(503, str(e))
    coords = [(req.start_row,req.start_col),(req.goal_row,req.goal_col)]
    for row,col in coords:
        if not (0<=row<data['rows'] and 0<=col<data['cols']):
            raise HTTPException(422,'Punto fuera del area del raster')
        if int(data['risk'][row,col]) not in (1,2,3) or not np.isfinite(data['dem'][row,col]):
            raise HTTPException(422,f'Punto ({row},{col}) bloqueado o sin datos')
    try:
        result=compare_profiles(risk=data['risk'], dem=data['dem'],
            start=coords[0],goal=coords[1],xres_m=data['xres'],yres_m=data['yres'])
    except (ValueError,RuntimeError) as e:
        raise HTTPException(422,str(e))
    return {'requested_start':coords[0],'requested_goal':coords[1],
            'profiles':result,'warning':'Simulacion experimental basada en pendientes; no apta para navegacion EVA real.'}

from backend.app.profile_api import router as profile_router

app.include_router(profile_router)


# MARS NAV V7: API adicional para la cuadricula de 5 km
from backend.app.v7_api import router as v7_router
app.include_router(v7_router)


# MARS NAV V9 CTX API
from backend.app.v9_api import router as v9_router
app.include_router(v9_router)


from backend.app.v9_point_assist import router as v9_point_assist_router
app.include_router(v9_point_assist_router)

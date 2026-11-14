"""Produce una imagen exacta de NxM sin ejes ni margenes para OpenLayers."""
from pathlib import Path
import numpy as np
import rasterio
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'data/processed/jezero_risk_map.tif'
out=ROOT/'data/processed/jezero_risk_clean.png'
with rasterio.open(source) as ds:
    classes=ds.read(1)
palette=np.array([
    [75,75,75],    # 0: sin datos
    [39,140,88],   # 1: baja
    [228,192,71],  # 2: moderada
    [233,137,51],  # 3: alta
    [198,65,65],   # 4: restringida
],dtype=np.uint8)
if not np.all(np.isin(classes,[0,1,2,3,4])):
    raise ValueError('Mapa de riesgo contiene categorias inesperadas')
Image.fromarray(palette[classes],mode='RGB').save(out,optimize=True)
print(f'Imagen para web: {out} ({classes.shape[1]}x{classes.shape[0]})')

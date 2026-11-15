"""Validate local V9 generated files and patch API URL for Vercel; safe to rerun."""
from pathlib import Path
root=Path(__file__).resolve().parents[1]
src=root/'frontend/src/v9.jsx'
if not src.exists(): raise SystemExit('MISSING frontend/src/v9.jsx')
s=src.read_text('utf-8')
old="const API='http://127.0.0.1:8000';"
new="const API=import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';"
if old in s:
    backup=src.with_name('v9.jsx.before_deploy.bak')
    if not backup.exists(): backup.write_text(s,'utf-8')
    src.write_text(s.replace(old,new,1),'utf-8')
    print('OK: URL de API configurable con VITE_API_URL')
elif new in s: print('OK: la URL ya es configurable')
else: raise SystemExit('No se encontro declaracion API esperada. Revisar frontend/src/v9.jsx manualmente.')
needed=[
 'data/processed/jezero_regional/jezero_ctx_dem_route_100m.tif',
 'data/processed/jezero_regional/jezero_ctx_risk_route_100m.tif',
 'frontend/public/maps/jezero_ctx_ortho_v9.png',
 'frontend/public/maps/jezero_ctx_risk_v9.png',
 'frontend/public/maps/jezero_ctx_terrain_v9.json',
]
for item in needed:
 p=root/item
 if not p.is_file() or p.stat().st_size==0: print('MISSING:',item)
 else: print('OK',item,round(p.stat().st_size/1024/1024,2),'MiB')
geo=root/'frontend/public/maps/jezero_geology_ctx_v9.geojson'
print('GEOLOGY', 'OK' if geo.exists() else 'OPTIONAL/NOT EXPORTED')
print('IMPORTANTE: no publicar el CTX DEM/ortho original de data/raw')

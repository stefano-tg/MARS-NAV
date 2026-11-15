# MARS NAV V9 — Jezero Scientific Mission Planner

**NASA Space Apps Challenge 2026 | Team THE BOYS6**  
*From Martian data to scientific decisions.*

[Watch the 30-second video demo](https://youtu.be/u02tQv4n-oc) | [View the seven-slide presentation](https://docs.google.com/presentation/d/1Sfpci2Pmu8rDHaU8aNtAtx3a4AN-NCBt/edit) | [NASA Space Apps team page](https://www.spaceappschallenge.org/2026/find-a-team/the-boys6/?tab=project)

## Overview

MARS NAV is an interactive research and educational prototype for planning scientific exploration in and around Jezero Crater on Mars. It combines NASA Mars Reconnaissance Orbiter terrain and imagery with geological mapping from the United States Geological Survey (USGS). The goal is to connect **scientific destination selection**, **terrain-aware route comparison**, and **illustrative mission-resource planning** in one accessible application.

MARS NAV is **not** a certified navigation system or rover/EVA safety tool.

## Project demonstration

**LIVE INTERACTIVE DEMO:** https://mars-nav-nu.vercel.app/v9.html

- **Video (30 seconds):** https://youtu.be/u02tQv4n-oc
- **Presentation (7 slides):** https://docs.google.com/presentation/d/1Sfpci2Pmu8rDHaU8aNtAtx3a4AN-NCBt/edit
- **Source code:** https://github.com/stefano-tg/MARS-NAV

The video shows a recording of the working application. The application is publicly available at https://mars-nav-nu.vercel.app/v9.html; the repository contains its code and instructions to run it locally.

## Key features

- **Regional 2D map:** CTX orbital imagery, terrain slope overlay and scientific waypoints.
- **3D terrain:** a simplified Three.js mesh with CTX orthomosaic texture, elevation and slope display modes.
- **Three A* route alternatives:** shortest, balanced and conservative, with start, destination and intermediate stops (up to five points in total).
- **Topographic summaries:** distance, ascent/descent, elevation profiles and proportions of slope classes.
- **USGS geology:** interactive map polygons, unit codes, geological labels and waypoint context where data are available.
- **Assisted waypoint selection:** suggests a nearby permitted cell for a restricted waypoint; the user decides whether to accept it.
- **Conceptual mission operations:** example rover categories, instrument selection and hypothetical energy/time/payload budgets, with JSON/Markdown exports.

## Scientific datasets

| Source | Use | Native information |
| --- | --- | --- |
| NASA MRO CTX Jezero DEM | Elevations, slopes, regional route planning | 20 m/pixel; approximately 89 × 101 km coverage |
| NASA MRO CTX Jezero orthomosaic | Orbital imagery and terrain texture | Approximately 5 m/pixel |
| NASA MRO HiRISE | Earlier local prototype | High-resolution local elevation/imagery |
| USGS SIM 3464 | Jezero and Nili Planum geological map | Published at 1:75,000 scale |

The **V9 routing grid** is resampled to approximately **100 m/cell** (1014 × 892). Slope visualization uses heuristic classes: **0–5° low, 5–10° moderate, 10–15° high, >15° restricted**. These are **not NASA-endorsed operational traversability limits**. The CTX mosaic has wider coverage than the mapped USGS polygons.

Official sources:

- [USGS — Jezero CTX elevation product](https://astrogeology.usgs.gov/search/map/mars_2020_science_investigation_ctx_dem_mosaic)
- [NASA MRO CTX DEM GeoTIFF (20 m)](https://asc-pds-services.s3.us-west-2.amazonaws.com/mosaic/mars2020_trn/CTX/ScienceInvestigationMaps_JPL/M20_JezeroCrater_CTXDEM_20m.tif)
- [NASA MRO CTX orthomosaic GeoTIFF (5 m)](https://asc-pds-services.s3.us-west-2.amazonaws.com/mosaic/mars2020_trn/CTX/ScienceInvestigationMaps_JPL/M20_JezeroCrater_CTXortho_mosaic_5m.tif)
- [USGS — Geologic Map of Jezero Crater and Nili Planum (SIM 3464)](https://pubs.usgs.gov/publication/sim3464)
- [HiRISE project](https://www.uahirise.org/)

## Technology

- **Frontend:** React, Vite, OpenLayers, Three.js, JavaScript, HTML and CSS.
- **API and route engine:** Python, FastAPI, Uvicorn, NumPy and grid-based A*.
- **Geospatial tools:** Rasterio, PyProj, SciPy, Pillow, Pyogrio, Shapely and GeoPandas.
- **Development:** Git, GitHub and Visual Studio Code.

## Local reproduction (Windows PowerShell)

### 1. Clone and install dependencies

Requires Python 3.12, Node.js and npm, and sufficient disk space for the source CTX rasters and processed maps.

```powershell
git clone https://github.com/stefano-tg/MARS-NAV.git
cd MARS-NAV
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install fastapi "uvicorn[standard]" numpy rasterio pyproj scipy pillow pyogrio shapely geopandas
cd frontend
npm install
cd ..
```

### 2. Download original CTX files

The original planetary rasters and generated map assets are excluded by `.gitignore` because of their size. They must be downloaded and processed locally.

```powershell
New-Item -ItemType Directory -Force data\raw\jezero_ctx | Out-Null
curl.exe -L --fail -o "data\raw\jezero_ctx\M20_JezeroCrater_CTXDEM_20m.tif" "https://asc-pds-services.s3.us-west-2.amazonaws.com/mosaic/mars2020_trn/CTX/ScienceInvestigationMaps_JPL/M20_JezeroCrater_CTXDEM_20m.tif"
curl.exe -L --fail -o "data\raw\jezero_ctx\M20_JezeroCrater_CTXortho_mosaic_5m.tif" "https://asc-pds-services.s3.us-west-2.amazonaws.com/mosaic/mars2020_trn/CTX/ScienceInvestigationMaps_JPL/M20_JezeroCrater_CTXortho_mosaic_5m.tif"
```

### 3. Build regional V9 assets

```powershell
.\.venv\Scripts\python.exe scripts\build_v9_ctx.py
```

This generates the regional DEM, risk grid, 2D PNG layers and 3D mesh data used by V9.

**Optional geology:** obtain the official USGS SIM 3464 file geodatabase and extract it so that this folder exists:

```text
data/raw/usgs_sim3464/sim3464_JezeroNili_FINAL/Geodatabase/Nili.gdb
```

Then run:

```powershell
.\.venv\Scripts\python.exe scripts\export_geology_ctx_v9.py
```

### 4. Launch backend and frontend

In the repository root, terminal 1:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

In terminal 2:

```powershell
cd frontend
npm run dev
```

Open **http://127.0.0.1:5173/v9.html**. Backend health and metadata checks: `http://127.0.0.1:8000/v9/health` and `/v9/map/meta`.

**Note:** the earlier V6.2 2-km and V7 5-km routes require separate processed local rasters that are not included in the repository. These instructions focus on V9 CTX.

## Scientific and engineering limitations

- At ~100 m/cell the route search cannot identify boulders, narrow obstacles, sand traps, soil mechanics or dynamic hazards.
- The terrain-risk classes and A* profile weights are **exploratory model choices**.
- CTX DEM/ortho coordinate metadata were checked and the products remapped into a common numerical grid, but independent, feature-level validation of all surface registration has not been completed.
- Geological unit contacts are not meter-accurate and USGS coverage is not global across the regional image.
- Rover recommendations, energy budgets, instrument masses, EVA figures and speeds are configurable **hypothetical** values, not validated NASA mission parameters.
- Different route profiles can coincide. Software use requires the data-processing steps above; it is not a hosted cloud service.

## AI / Super Intelligence assistance disclosure

THE BOYS6 used **OpenAI ChatGPT** for brainstorming, research support, code writing/debugging, interpreting geospatial outputs and preparing the English presentation, documentation and edited video. The route computation uses a conventional A* algorithm and does **not** incorporate an embedded generative AI or trained ML model. Original elevation and geology datasets come from NASA/USGS, **not synthetic AI terrain**. Synthetic narration or music, if used in the demo, should be acknowledged in the video description and metadata; illustrative AI-generated imagery must be visibly labeled.

The project evolved through multiple development iterations. Work predating the official hackathon should be disclosed accurately in any eligibility review.

## Team

**THE BOYS6 — NASA Space Apps Challenge 2026**  
Project: **MARS NAV V9 — Jezero Scientific Mission Planner**

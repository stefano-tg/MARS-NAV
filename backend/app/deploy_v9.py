"""MARS NAV V9 public deployment: exposes only the CTX route-planning APIs."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.v9_api import router as v9_router
from backend.app.v9_point_assist import router as assist_router

app = FastAPI(title="MARS NAV V9 | THE BOYS6", version="0.9.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
    allow_credentials=False,
)
app.include_router(v9_router)
app.include_router(assist_router)

@app.get("/")
def landing():
    return {"project": "MARS NAV V9", "team": "THE BOYS6", "health": "/v9/health"}

import sys
from pathlib import Path

from api.routers import context, explain
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from models.explainability import ModelArtifacts
from api.routers import valuation, anomaly, health
from api.routers import scrape


@asynccontextmanager
async def lifespan(app: FastAPI):
    ModelArtifacts.get()
    yield


app = FastAPI(
    title="HouseWise AI",
    description="API de valoración inmobiliaria explicable con IA",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router,    prefix="/health")
app.include_router(valuation.router, prefix="/api/v1")
app.include_router(anomaly.router,   prefix="/api/v1")
app.include_router(context.router,   prefix="/api/v1")
app.include_router(scrape.router, prefix="/api/v1")
app.include_router(explain.router, prefix="/api/v1")  # ← añadir esta línea

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
import sys
from pathlib import Path
from api.routers import context, explain
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from models.explainability import ModelArtifacts
from api.routers import valuation, anomaly, health, scrape
from api import logger   # ── LOG

@asynccontextmanager
async def lifespan(app: FastAPI):
    ModelArtifacts.get()
    yield

app = FastAPI(
    title="Inmovaloria API",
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

# ── Middleware global de errores ──────────────────────────────────────────────
# Captura cualquier excepción no controlada y la logea antes de devolver 500.
# Los errores controlados (HTTPException) los logea cada router individualmente.
@app.middleware("http")
async def error_logging_middleware(request: Request, call_next):
    try:
        response = await call_next(request)
        return response
    except Exception as exc:
        logger.log_error(
            endpoint=str(request.url.path),
            error_type=type(exc).__name__,
            status_code=500,
            client_ip=logger.get_client_ip(request) if request.client else None,
        )
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

app.include_router(health.router,    prefix="/health")
app.include_router(valuation.router, prefix="/api/v1")
app.include_router(anomaly.router,   prefix="/api/v1")
app.include_router(context.router,   prefix="/api/v1")
app.include_router(explain.router,   prefix="/api/v1")
app.include_router(scrape.router,    prefix="/api/v1")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

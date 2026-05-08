"""
context.py — Endpoint de contexto geoespacial Open Data Valencia.

GET /api/v1/context?lat=39.47&lon=-0.37
Devuelve las capas Open Data filtradas por proximidad al inmueble:
  - barrio + índice de vulnerabilidad
  - paradas de transporte cercanas
  - centros educativos cercanos
  - zonas verdes cercanas
"""

from fastapi import APIRouter, HTTPException, Query
from etl.enricher import get_context

router = APIRouter(tags=["context"])


@router.get("/context")
def get_location_context(
    lat: float = Query(..., ge=39.0, le=40.0, description="Latitud (Valencia ~39.47)"),
    lon: float = Query(..., ge=-1.0, le=0.0, description="Longitud (Valencia ~-0.37)"),
):
    """
    Devuelve el contexto geoespacial Open Data para una coordenada.
    Usado por el frontend para pintar las capas en el mapa Leaflet.
    """
    try:
        return get_context(lat, lon)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
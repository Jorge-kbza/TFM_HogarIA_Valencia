"""
api/cache.py

Capa de caché Redis para Inmovaloria.
Centraliza toda la lógica de Redis: conexión, get/set, hits, refresh probabilístico
y el registro de single-flight para evitar scrapings duplicados.

Importar desde los routers:
    from api import cache
    cached = await cache.get(url_hash)
"""

import json
import math
import random
import time
import asyncio
import os
from typing import Optional

# ── Config ────────────────────────────────────────────────────────────────────

REDIS_URL   = os.getenv("REDIS_URL", "redis://redis:6379")
REDIS_TTL   = 60 * 60 * 96   # 96 horas en segundos
BETA        = 1.0             # factor refresh probabilístico
SCRAPE_TIME = 15.0            # tiempo medio de scraping en segundos (calibrar si cambia)

# ── Conexión ──────────────────────────────────────────────────────────────────

_client = None

async def get_client():
    """Devuelve el cliente Redis, creándolo si no existe. Devuelve None si no disponible."""
    global _client
    if _client is None:
        try:
            import redis.asyncio as aioredis
            _client = aioredis.from_url(REDIS_URL, decode_responses=True)
            await _client.ping()
        except Exception as e:
            print(f"[cache] Redis no disponible: {e}")
            _client = None
    return _client

# ── Refresh probabilístico ────────────────────────────────────────────────────

def _should_refresh(timestamp_cached: float) -> bool:
    """
    Decide si refrescar la entrada antes de que expire el TTL.
    Fórmula estándar de early expiration:
        P(refresh) = exp(-(ttl_restante) / (beta * scrape_time))
    Empieza a refrescar cuando queda ~1x el tiempo de scraping de TTL restante.
    """
    elapsed   = time.time() - timestamp_cached
    remaining = REDIS_TTL - elapsed
    if remaining <= 0:
        return True
    prob = math.exp(-remaining / (BETA * SCRAPE_TIME))
    return random.random() < prob

# ── Single-flight ─────────────────────────────────────────────────────────────
# Evita que peticiones concurrentes de la misma URL lancen múltiples scrapings.
# El primero lanza Apify; los demás esperan el asyncio.Event y leen de Redis.

_in_flight: dict[str, asyncio.Event] = {}

def is_in_flight(key: str) -> bool:
    return key in _in_flight

def get_event(key: str) -> asyncio.Event:
    return _in_flight[key]

def register_flight(key: str) -> asyncio.Event:
    event = asyncio.Event()
    _in_flight[key] = event
    return event

def resolve_flight(key: str) -> None:
    event = _in_flight.pop(key, None)
    if event:
        event.set()

# ── Operaciones de caché ──────────────────────────────────────────────────────

async def get(key: str) -> Optional[dict]:
    """
    Devuelve la entrada cacheada si existe y no toca refresh probabilístico.
    Devuelve None si no existe, expiró o toca refrescar.
    """
    r = await get_client()
    if not r:
        return None
    try:
        raw = await r.get(f"scrape:{key}")
        if not raw:
            return None
        entry = json.loads(raw)
        if _should_refresh(entry.get("timestamp_cached", 0)):
            return None
        return entry
    except Exception:
        return None

async def set(key: str, data: dict, titulo: str, barrio: str, duration_ms: int) -> None:
    """
    Guarda el resultado del scraping con metadata completa.
    Estructura:
        data               → campos del ScrapeResponse
        timestamp_cached   → unix timestamp de cuando se cacheó
        ttl_seconds        → TTL configurado
        hits               → veces servido desde caché
        last_requested     → último acceso
        scrape_duration_ms → cuánto tardó el scraping original
        titulo             → título del anuncio (para métricas)
        barrio             → barrio del anuncio (para métricas)
    """
    r = await get_client()
    if not r:
        return
    try:
        entry = {
            "data":               data,
            "timestamp_cached":   time.time(),
            "ttl_seconds":        REDIS_TTL,
            "hits":               0,
            "last_requested":     time.time(),
            "scrape_duration_ms": duration_ms,
            "titulo":             titulo,
            "barrio":             barrio,
        }
        await r.setex(f"scrape:{key}", REDIS_TTL, json.dumps(entry))
    except Exception:
        pass

async def increment_hits(key: str) -> int:
    """
    Incrementa el contador de hits de una entrada y actualiza last_requested.
    Devuelve el total de hits acumulados.
    """
    r = await get_client()
    if not r:
        return 0
    try:
        raw = await r.get(f"scrape:{key}")
        if not raw:
            return 0
        entry                   = json.loads(raw)
        entry["hits"]          += 1
        entry["last_requested"] = time.time()
        ttl_remaining = max(1, int(REDIS_TTL - (time.time() - entry["timestamp_cached"])))
        await r.setex(f"scrape:{key}", ttl_remaining, json.dumps(entry))
        return entry["hits"]
    except Exception:
        return 0
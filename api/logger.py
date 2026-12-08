"""
api/logger.py

Logger estructurado centralizado para Inmovaloria.
Escribe eventos JSON a logs/api_events.log → Filebeat → Elasticsearch → Kibana.

Eventos:
  valuation  → cada valoración completada
  scrape     → cada scraping (Apify o caché Redis)
  api_error  → errores de validación y excepciones
"""

import json
import logging
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# ── Fichero de log ────────────────────────────────────────────────────────────

LOG_PATH = Path(__file__).resolve().parent.parent / "logs" / "api_events.log"
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

_file_handler = logging.FileHandler(LOG_PATH, encoding="utf-8")
_file_handler.setFormatter(logging.Formatter("%(message)s"))

_logger = logging.getLogger("inmovaloria.events")
_logger.setLevel(logging.INFO)
_logger.addHandler(_file_handler)
_logger.propagate = False

# ── Helpers ───────────────────────────────────────────────────────────────────
def get_client_ip(request) -> str:
    """
    Obtiene la IP real del cliente, incluso detrás de un reverse proxy Nginx.
    Prioridad: X-Real-IP > X-Forwarded-For > request.client.host
    """
    real_ip = request.headers.get("x-real-ip")
    if real_ip:
        return real_ip.strip()
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        # X-Forwarded-For puede ser una lista "client, proxy1, proxy2"
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"

def _hash(value: str) -> str:
    """SHA-256 truncado a 16 chars — pseudonimización RGPD."""
    return hashlib.sha256(value.encode()).hexdigest()[:16]

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

def _write(event: dict) -> None:
    _logger.info(json.dumps(event, ensure_ascii=False))

# ── Eventos públicos ──────────────────────────────────────────────────────────

def log_valuation(
    *,
    barrio: Optional[str],
    distrito: Optional[str],
    sqm: Optional[int],
    rooms: Optional[int],
    year_built: Optional[int],
    precio_anunciado: int,
    precio_estimado: int,
    desviacion_pct: float,
    veredicto: str,
    top_shap_feature: str,
    anomaly_score: float,
    anomaly_level: str,
    input_method: str,           # "scrape" | "manual"
    client_ip: Optional[str] = None,
    country: Optional[str] = None,
    city_geo: Optional[str] = None,
    session_id: Optional[str] = None,
) -> None:
    _write({
        "timestamp":        _now(),
        "event_type":       "valuation",
        "barrio":           barrio,
        "distrito":         distrito,
        "sqm":              sqm,
        "rooms":            rooms,
        "year_built":       year_built,
        "precio_anunciado": precio_anunciado,
        "precio_estimado":  precio_estimado,
        "desviacion_pct":   round(desviacion_pct, 2),
        "veredicto":        veredicto,
        "top_shap_feature": top_shap_feature,
        "anomaly_score":    round(anomaly_score, 1),
        "anomaly_level":    anomaly_level,
        "input_method":     input_method,
        "ip_hash":          _hash(client_ip) if client_ip else None,
        "country":          country,
        "city_geo":         city_geo,
        "session_id":       session_id,
    })


def log_scrape(
    *,
    url: str,
    success: bool,
    duration_ms: int,
    cache_hit: bool = False,
    cache_hits_total: int = 0,   # total de veces servido desde caché (0 = primera vez)
    titulo: Optional[str] = None, # título del anuncio — para ver qué pisos se consultan más
    barrio: Optional[str] = None, # barrio del anuncio — para métricas geográficas
    client_ip: Optional[str] = None,
) -> None:
    _write({
        "timestamp":        _now(),
        "event_type":       "scrape",
        "url_hash":         _hash(url),      # nunca URL cruda — RGPD
        "success":          success,
        "duration_ms":      duration_ms,
        "cache_hit":        cache_hit,
        "cache_hits_total": cache_hits_total,
        "titulo":           titulo,
        "barrio":           barrio,
        "ip_hash":          _hash(client_ip) if client_ip else None,
    })


def log_error(
    *,
    endpoint: str,
    error_type: str,
    status_code: int,
    client_ip: Optional[str] = None,
) -> None:
    _write({
        "timestamp":   _now(),
        "event_type":  "api_error",
        "endpoint":    endpoint,
        "error_type":  error_type,
        "status_code": status_code,
        "ip_hash":     _hash(client_ip) if client_ip else None,
    })


def log_llm_error(
    *,
    provider: str,
    model: str,
    error_type: str,
    status_code: Optional[int] = None,
) -> None:
    """
    Registra un fallo de un proveedor LLM. No guarda el mensaje de la
    excepción: los errores de autenticación pueden incluir parte de la clave.
    """
    _write({
        "timestamp":   _now(),
        "event_type":  "llm_error",
        "endpoint":    "/api/v1/explain",
        "provider":    provider,
        "model":       model,
        "error_type":  error_type,
        "status_code": status_code,
    })

"""
api/logger.py

Logger estructurado centralizado para Inmovaloria.
Escribe eventos JSON a logs/api_events.log → Filebeat → Elasticsearch → Kibana.

Eventos registrados:
  - valuation   → cada valoración completada
  - scrape      → cada scraping de Apify
  - api_error   → errores de validación y excepciones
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

# Logger de Python que escribe SOLO a fichero, sin mezclarse con uvicorn
_file_handler = logging.FileHandler(LOG_PATH, encoding="utf-8")
_file_handler.setFormatter(logging.Formatter("%(message)s"))   # solo el JSON, sin prefijo

_logger = logging.getLogger("inmovaloria.events")
_logger.setLevel(logging.INFO)
_logger.addHandler(_file_handler)
_logger.propagate = False   # no subir a uvicorn/root logger


# ── Helpers ───────────────────────────────────────────────────────────────────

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
    # Inmueble
    barrio: Optional[str],
    distrito: Optional[str],
    sqm: Optional[int],
    rooms: Optional[int],
    year_built: Optional[int],
    # Resultado modelo
    precio_anunciado: int,
    precio_estimado: int,
    desviacion_pct: float,
    veredicto: str,               # ganga | precio_justo | sobrevalorado
    top_shap_feature: str,
    # Anomalía
    anomaly_score: float,
    anomaly_level: str,           # normal | inusual | muy_inusual
    # Origen del dato
    input_method: str,            # scrape | manual
    # Usuario anonimizado
    client_ip: Optional[str] = None,
    country: Optional[str] = None,
    city_geo: Optional[str] = None,
    session_id: Optional[str] = None,
) -> None:
    _write({
        "timestamp":        _now(),
        "event_type":       "valuation",
        # Inmueble
        "barrio":           barrio,
        "distrito":         distrito,
        "sqm":              sqm,
        "rooms":            rooms,
        "year_built":       year_built,
        # Modelo
        "precio_anunciado": precio_anunciado,
        "precio_estimado":  precio_estimado,
        "desviacion_pct":   round(desviacion_pct, 2),
        "veredicto":        veredicto,
        "top_shap_feature": top_shap_feature,
        # Anomalía
        "anomaly_score":    round(anomaly_score, 1),
        "anomaly_level":    anomaly_level,
        # Origen
        "input_method":     input_method,
        # Usuario (RGPD — nunca IP cruda)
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
    client_ip: Optional[str] = None,
) -> None:
    _write({
        "timestamp":         _now(),
        "event_type":        "scrape",
        "url_hash":          _hash(url),          # nunca la URL cruda (puede tener IDs personales)
        "success":           success,
        "duration_ms":       duration_ms,
        "cache_hit":         cache_hit,
        "ip_hash":           _hash(client_ip) if client_ip else None,
    })


def log_error(
    *,
    endpoint: str,
    error_type: str,
    status_code: int,
    client_ip: Optional[str] = None,
) -> None:
    _write({
        "timestamp":    _now(),
        "event_type":   "api_error",
        "endpoint":     endpoint,
        "error_type":   error_type,
        "status_code":  status_code,
        "ip_hash":      _hash(client_ip) if client_ip else None,
    })
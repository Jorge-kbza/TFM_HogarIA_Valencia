"""
api/routers/scrape.py — Endpoint de scraping de Idealista.

POST /api/v1/scrape
Recibe una URL de Idealista, scrape el anuncio, lo enriquece con Open Data
y devuelve un payload listo para /valuation y /anomaly.

Uso:
    POST /api/v1/scrape
    {"url": "https://www.idealista.com/inmueble/111339331/"}
"""

import re
import subprocess
import json
import os
import tempfile
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, HttpUrl

from etl.enricher import enrich_single

router = APIRouter(tags=["scrape"])

# ── Schemas ──────────────────────────────────────────────────────────────────

class ScrapeRequest(BaseModel):
    url: str


class ScrapeResponse(BaseModel):
    # Datos del anuncio scrapeados
    referencia: str | None = None
    titulo: str | None = None
    barrio: str | None = None
    descripcion: str | None = None
    certificado_energetico: str | None = None

    # Payload listo para /valuation y /anomaly
    valuation_payload: dict


# ── Utilidades de parseo ──────────────────────────────────────────────────────

def _parse_precio(texto: str | None) -> int | None:
    """'1.495.000 €' → 1495000"""
    if not texto:
        return None
    numeros = re.sub(r"[^\d]", "", texto.split("€")[0])
    return int(numeros) if numeros else None


def _parse_metros(texto: str | None) -> int | None:
    """'289 m² construidos, 255 m² útiles' → 289"""
    if not texto:
        return None
    m = re.search(r"(\d+)\s*m²", texto)
    return int(m.group(1)) if m else None


def _parse_int(texto: str | None) -> int | None:
    """'3 habitaciones' → 3"""
    if not texto:
        return None
    m = re.search(r"(\d+)", texto)
    return int(m.group(1)) if m else None


def _parse_planta(texto: str | None) -> str | None:
    """
    'Planta 1ª exterior' → '1ª'
    'Planta baja'        → 'Bajo'
    'Sótano'             → 'Sótano'
    'Ático'              → 'Ático'
    """
    if not texto:
        return None
    t = texto.lower()
    if "sótano" in t or "sotano" in t:
        return "Sótano"
    if "ático" in t or "atico" in t:
        return "Ático"
    if "baja" in t or "bajo" in t:
        return "Bajo"
    m = re.search(r"(\d+)[ªº]", texto)
    if m:
        return f"{m.group(1)}ª"
    return None


def _parse_year_built(extras: list[str]) -> int | None:
    """Busca 'Construido en 1959' en la lista de extras."""
    for e in extras:
        m = re.search(r"construido en (\d{4})", e, re.IGNORECASE)
        if m:
            return int(m.group(1))
    return None


def _parse_coords(ubicacion: str | None) -> tuple[float | None, float | None]:
    """'39.47128530,-0.38080270' → (39.47128530, -0.38080270)"""
    if not ubicacion:
        return None, None
    try:
        parts = ubicacion.split(",")
        return float(parts[0].strip()), float(parts[1].strip())
    except Exception:
        return None, None


def _extras_flag(extras: list[str], *keywords: str) -> bool:
    """True si algún extra contiene alguna de las keywords."""
    extras_lower = " ".join(extras).lower()
    return any(kw.lower() in extras_lower for kw in keywords)


def _parse_city(barrio: str | None) -> str:
    """Infiere la ciudad del campo barrio. Solo Valencia soportada."""
    if not barrio:
        return "Valencia"
    b = barrio.lower()
    if "valència" in b or "valencia" in b:
        return "Valencia"
    if "barcelona" in b:
        return "Barcelona"
    if "madrid" in b:
        return "Madrid"
    return "Valencia"


def _orientation_score(extras: list[str]) -> dict:
    """Intenta inferir orientación desde extras/descripción."""
    texto = " ".join(extras).lower()
    return {
        "orientation_south": "sur" in texto or "south" in texto,
        "orientation_north": "norte" in texto or "north" in texto,
        "orientation_east":  "este" in texto or "east" in texto,
        "orientation_west":  "oeste" in texto or "west" in texto,
    }


# ── Scraper ───────────────────────────────────────────────────────────────────

SCRAPER_PATH = Path(__file__).resolve().parent.parent.parent / "scraper" / "idealista_scraper_anuncio.py"
SCRAPER_PYTHON = Path(__file__).resolve().parent.parent.parent / "scraper" / ".venv" / "bin" / "python"

def _run_scraper(url: str) -> dict:
    """
    Ejecuta el scraper de Idealista en un subproceso y devuelve el JSON crudo.
    Requiere DISPLAY=:99 (Xvfb corriendo) en el sistema.
    """
    if not SCRAPER_PATH.exists():
        raise HTTPException(
            status_code=500,
            detail=f"Scraper no encontrado en {SCRAPER_PATH}"
        )

    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        python_bin = str(SCRAPER_PYTHON) if SCRAPER_PYTHON.exists() else "python3"

        result = subprocess.run(
            [python_bin, str(SCRAPER_PATH), "--url", url, "--output", tmp_path],
            capture_output=True,
            text=True,
            timeout=120,
            env={
                **os.environ,
                "DISPLAY": os.environ.get("DISPLAY", ":99"),
            },
        )

        if result.returncode != 0:
            raise HTTPException(
                status_code=502,
                detail=f"Error en el scraper: {result.stderr[-500:]}"
            )

        with open(tmp_path, encoding="utf-8") as f:
            return json.load(f)

    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="Timeout scrapeando el anuncio")
    except json.JSONDecodeError:
        raise HTTPException(status_code=502, detail="El scraper no devolvió JSON válido")
    finally:
        Path(tmp_path).unlink(missing_ok=True)


# ── Transformación scraper → ValuationRequest ─────────────────────────────────

def _transform(raw: dict) -> dict:
    """
    Convierte el JSON crudo del scraper al formato de ValuationRequest.
    Enriquece con Open Data Valencia usando las coordenadas.
    """
    extras = raw.get("extras") or []
    lat, lon = _parse_coords(raw.get("ubicacion"))

    # Enriquecimiento Open Data (transport, colegios, zonas verdes, vulnerabilidad)
    opendata = {}
    if lat and lon:
        try:
            enriched = enrich_single(lat, lon)
            opendata = enriched
        except Exception:
            pass

    distance_metro_km = None
    if opendata.get("dist_transporte_min_m"):
        # El enricher devuelve metros, el modelo espera km
        distance_metro_km = round(opendata["dist_transporte_min_m"] / 1000, 4)

    payload = {
        # Ciudad
        "city": _parse_city(raw.get("barrio")),

        # Precio
        "announced_price": _parse_precio(raw.get("precio")),

        # Superficie
        "sqm_built": _parse_metros(raw.get("metros")),

        # Distribución
        "rooms":     _parse_int(raw.get("habitaciones")),
        "bathrooms": _parse_int(raw.get("banos")),

        # Ubicación
        "latitude":  lat,
        "longitude": lon,

        # Edificio
        "floor":          _parse_planta(raw.get("planta")),
        "has_elevator":   _extras_flag(extras, "ascensor"),
        "year_built":     _parse_year_built(extras),
        "building_floors": None,  # no disponible en Idealista
        "building_units":  None,

        # Extras
        "has_ac":          _extras_flag(extras, "aire acondicionado", "A/C"),
        "has_terrace":     _extras_flag(extras, "terraza"),
        "has_parking":     _extras_flag(extras, "garaje", "parking", "plaza de"),
        "has_storage_room":_extras_flag(extras, "trastero"),
        "has_wardrobe":    _extras_flag(extras, "armario", "armarios"),
        "has_pool":        _extras_flag(extras, "piscina"),
        "has_doorman":     _extras_flag(extras, "conserjería", "conserje", "portero"),
        "has_garden":      _extras_flag(extras, "jardín", "jardin"),
        "is_duplex":       _extras_flag(extras, "dúplex", "duplex"),
        "is_studio":       _extras_flag(extras, "estudio"),
        "is_top_floor":    _extras_flag(extras, "ático", "atico", "última planta"),

        # Orientación (inferida de extras)
        **_orientation_score(extras),

        # Calidad — amenity_id no disponible desde Idealista, usamos valor por defecto
        "amenity_id":        2,
        "cadastral_quality": None,
        "built_type_1":      False,
        "built_type_2":      True,   # vivienda estándar
        "built_type_3":      False,

        # Distancia metro (desde Open Data)
        "distance_metro": distance_metro_km,
    }

    return payload


# ── Endpoint ──────────────────────────────────────────────────────────────────

@router.post("/scrape", response_model=ScrapeResponse)
async def scrape(request: ScrapeRequest):
    """
    Scrape un anuncio de Idealista y devuelve los datos listos para /valuation.

    - Ejecuta el scraper Selenium en el VPS
    - Parsea y normaliza todos los campos
    - Enriquece con Open Data Valencia (metro, colegios, zonas verdes)
    - Devuelve el payload listo para pasar directamente a /valuation o /anomaly
    """
    url = request.url
    if "idealista.com/inmueble/" not in url:
        raise HTTPException(
            status_code=400,
            detail="La URL debe ser un anuncio de Idealista (idealista.com/inmueble/...)"
        )

    # 1. Scrape
    raw = _run_scraper(url)

    # 2. Transformar
    valuation_payload = _transform(raw)

    # 3. Validar campos obligatorios
    missing = [k for k in ["announced_price", "sqm_built", "rooms", "bathrooms", "latitude", "longitude"]
               if not valuation_payload.get(k)]
    if missing:
        raise HTTPException(
            status_code=422,
            detail=f"No se pudieron extraer los campos: {missing}. "
                   f"Puede que el anuncio esté caducado o bloqueado."
        )

    return ScrapeResponse(
        referencia=raw.get("referencia"),
        titulo=raw.get("titulo"),
        barrio=raw.get("barrio"),
        descripcion=raw.get("descripcion"),
        certificado_energetico=raw.get("certificado_energetico"),
        valuation_payload=valuation_payload,
    )
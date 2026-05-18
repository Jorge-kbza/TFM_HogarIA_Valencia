"""
api/routers/scrape.py — igual que antes, con log_scrape añadido.
Solo se han añadido las líneas marcadas con # ── LOG
"""

import os, json, asyncio, time
from typing import Optional
import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from api import logger   # ── LOG

APIFY_TOKEN   = os.getenv("APIFY_TOKEN")
ACTOR_ID      = "OTe82JNUGa93aVcRc"
APIFY_RUN_URL = f"https://api.apify.com/v2/acts/{ACTOR_ID}/runs"
POLL_INTERVAL = 3
POLL_TIMEOUT  = 120

USE_REDIS = False
REDIS_TTL = 60 * 60 * 24 * 7

async def cache_get(key: str) -> Optional[dict]:
    if not USE_REDIS:
        return None

async def cache_set(key: str, value: dict) -> None:
    if not USE_REDIS:
        return

class ScrapeRequest(BaseModel):
    url: str

class ScrapeResponse(BaseModel):
    adid:             Optional[str]   = None
    titulo:           Optional[str]   = None
    barrio:           Optional[str]   = None
    descripcion:      Optional[str]   = None
    fuente_url:       Optional[str]   = None
    city:             str             = "Valencia"
    announced_price:  Optional[int]   = None
    sqm_built:        Optional[int]   = None
    sqm_usable:       Optional[int]   = None
    rooms:            Optional[int]   = None
    bathrooms:        Optional[int]   = None
    latitude:         Optional[float] = None
    longitude:        Optional[float] = None
    floor:            Optional[str]   = None
    year_built:       Optional[int]   = None
    has_elevator:     bool = False
    has_ac:           bool = False
    has_terrace:      bool = False
    has_parking:      bool = False
    parking_included: bool = False
    has_storage_room: bool = False
    has_wardrobe:     bool = False
    has_pool:         bool = False
    has_garden:       bool = False
    is_duplex:        bool = False
    is_studio:        bool = False
    is_top_floor:     bool = False
    orientation_south:bool = False
    orientation_north:bool = False
    orientation_east: bool = False
    orientation_west: bool = False


def map_apify_to_response(item: dict) -> ScrapeResponse:
    chars  = item.get("moreCharacteristics", {})
    ubic   = item.get("ubication", {})
    texts  = item.get("translatedTexts", {})
    feature_phrases = []
    for section in texts.get("characteristicsDescriptions", []):
        for f in section.get("detailFeatures", []):
            feature_phrases.append(f.get("phrase", "").lower())
    descripcion = ""
    for comment in item.get("comments", []):
        if comment.get("language") == "en":
            descripcion = comment.get("propertyComment", "")
            break
    if not descripcion:
        descripcion = item.get("propertyComment", "")
    orientation_str   = next((p for p in feature_phrases if p.startswith("orientation")), "")
    year_built = None
    for phrase in feature_phrases:
        if phrase.startswith("built in "):
            try: year_built = int(phrase.replace("built in ", "").strip())
            except ValueError: pass
    floor_raw = chars.get("floor")
    floor = None
    if floor_raw is not None:
        floor_map = {"bj": "Bajo", "en": "Entresuelo", "ss": "Sótano", "st": "Sótano"}
        floor = floor_map.get(str(floor_raw).lower(), f"{floor_raw}ª")
    price = item.get("price") or item.get("priceInfo", {}).get("amount")
    return ScrapeResponse(
        adid             = str(item.get("adid", "")),
        titulo           = texts.get("title") or item.get("suggestedTexts", {}).get("title"),
        barrio           = ubic.get("administrativeAreaLevel3") or ubic.get("locationName"),
        descripcion      = descripcion[:500] if descripcion else None,
        fuente_url       = item.get("basicInfo", {}).get("originalUrl") or item.get("detailWebLink"),
        announced_price  = int(price) if price else None,
        sqm_built        = chars.get("constructedArea"),
        sqm_usable       = chars.get("usableArea"),
        rooms            = chars.get("roomNumber"),
        bathrooms        = chars.get("bathNumber"),
        latitude         = ubic.get("latitude"),
        longitude        = ubic.get("longitude"),
        floor            = floor,
        year_built       = year_built,
        has_elevator     = bool(chars.get("lift", False)),
        is_duplex        = bool(chars.get("isDuplex", False)),
        is_studio        = bool(chars.get("isStudio", False)),
        is_top_floor     = bool(chars.get("isPenthouse", False)),
        has_storage_room = bool(chars.get("boxroom", False)),
        has_pool         = bool(chars.get("swimmingPool", False)),
        has_garden       = bool(chars.get("garden", False)),
        has_terrace      = any("terrace" in p for p in feature_phrases),
        has_parking      = any("parking" in p for p in feature_phrases),
        parking_included = any("parking space included" in p for p in feature_phrases),
        has_wardrobe     = any("fitted wardrobe" in p for p in feature_phrases),
        has_ac           = any("air condition" in p for p in feature_phrases),
        orientation_south= "south" in orientation_str,
        orientation_north= "north" in orientation_str,
        orientation_east = "east"  in orientation_str,
        orientation_west = "west"  in orientation_str,
    )


router = APIRouter()

@router.post("/scrape", response_model=ScrapeResponse)
async def scrape(request: ScrapeRequest, req: Request):   # ── LOG: añadido req
    if not APIFY_TOKEN:
        raise HTTPException(status_code=500, detail="APIFY_TOKEN no configurado en .env")
    url = request.url.strip()
    if "idealista.com" not in url:
        raise HTTPException(status_code=400, detail="La URL debe ser de idealista.com")

    t_start = time.monotonic()   # ── LOG: timer

    # 1. Caché Redis
    cached = await cache_get(url)
    if cached:
        logger.log_scrape(          # ── LOG: cache hit
            url=url, success=True,
            duration_ms=int((time.monotonic() - t_start) * 1000),
            cache_hit=True,
            client_ip=req.client.host,
        )
        return ScrapeResponse(**cached)

    # 2. Lanzar Apify
    run_input = {
        "startUrls": [url], "maxItems": 1, "monitoringMode": False,
        "proxy": {"useApifyProxy": True, "apifyProxyGroups": ["RESIDENTIAL"]},
    }
    async with httpx.AsyncClient(timeout=30) as client:
        launch = await client.post(f"{APIFY_RUN_URL}?token={APIFY_TOKEN}", json=run_input)

    if launch.status_code not in (200, 201):
        logger.log_scrape(          # ── LOG: fallo lanzamiento
            url=url, success=False,
            duration_ms=int((time.monotonic() - t_start) * 1000),
            client_ip=req.client.host,
        )
        raise HTTPException(status_code=502, detail=f"Error lanzando Apify: {launch.status_code}")

    run_data   = launch.json()
    run_id     = run_data["data"]["id"]
    dataset_id = run_data["data"]["defaultDatasetId"]

    # 3. Polling
    status_url  = f"https://api.apify.com/v2/actor-runs/{run_id}?token={APIFY_TOKEN}"
    dataset_url = f"https://api.apify.com/v2/datasets/{dataset_id}/items?token={APIFY_TOKEN}"

    elapsed = 0
    async with httpx.AsyncClient(timeout=30) as client:
        while elapsed < POLL_TIMEOUT:
            await asyncio.sleep(POLL_INTERVAL)
            elapsed += POLL_INTERVAL
            status = (await client.get(status_url)).json().get("data", {}).get("status", "")

            if status == "SUCCEEDED":
                items = (await client.get(dataset_url)).json()
                if not items:
                    logger.log_scrape(url=url, success=False,   # ── LOG
                        duration_ms=int((time.monotonic() - t_start) * 1000),
                        client_ip=req.client.host)
                    raise HTTPException(status_code=404, detail="Apify no devolvió resultados")

                result = map_apify_to_response(items[0])
                await cache_set(url, result.model_dump())

                logger.log_scrape(                              # ── LOG: éxito
                    url=url, success=True,
                    duration_ms=int((time.monotonic() - t_start) * 1000),
                    cache_hit=False,
                    client_ip=req.client.host,
                )
                return result

            if status in ("FAILED", "ABORTED", "TIMED-OUT"):
                logger.log_scrape(url=url, success=False,       # ── LOG
                    duration_ms=int((time.monotonic() - t_start) * 1000),
                    client_ip=req.client.host)
                raise HTTPException(status_code=502, detail=f"Apify run falló: {status}")

    logger.log_scrape(url=url, success=False,                   # ── LOG: timeout
        duration_ms=int((time.monotonic() - t_start) * 1000),
        client_ip=req.client.host)
    raise HTTPException(status_code=504, detail="Timeout esperando respuesta de Apify")
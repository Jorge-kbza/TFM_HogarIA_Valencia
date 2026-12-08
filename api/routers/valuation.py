from fastapi import APIRouter, Depends, HTTPException, Request
from api.schemas.request import ValuationRequest
from api.schemas.response import ValuationResponse
from api.dependencies import get_artifacts
from models.explainability import explain_prediction, ModelArtifacts
from api import logger

router = APIRouter()

@router.post("/valuation", response_model=ValuationResponse)
async def valuation(
    request: ValuationRequest,
    req: Request,
    artifacts: ModelArtifacts = Depends(get_artifacts)
):
    if request.city not in ["Madrid", "Barcelona", "Valencia"]:
        logger.log_error(
            endpoint="/api/v1/valuation",
            error_type="UnsupportedCity",
            status_code=400,
            client_ip=logger.get_client_ip(req),
        )
        raise HTTPException(
            status_code=400,
            detail=f"Ciudad no soportada: {request.city}. "
                   f"Opciones: Madrid, Barcelona, Valencia"
        )

    result = explain_prediction(
        listing=request.model_dump(),
        city=request.city,
        announced_price=request.announced_price,
        artifacts=artifacts,
    )

    # ── Log del evento ────────────────────────────────────────────────────────
    try:
            top_factors = result.get("top_factors", [])
            top_feature = top_factors[0]["factor"] if top_factors else "unknown"
            logger.log_valuation(
                barrio           = getattr(request, "barrio", None),
                distrito         = getattr(request, "distrito", None),
                sqm              = request.sqm_built,
                rooms            = request.rooms,
                year_built       = getattr(request, "year_built", None),
                precio_anunciado = request.announced_price,
                precio_estimado  = result.get("predicted_price_total", 0),
                desviacion_pct   = result.get("deviation_pct", 0),
                veredicto        = result.get("verdict", "unknown"),
                top_shap_feature = top_feature,
                anomaly_score    = 0,
                anomaly_level    = "n/a",
                input_method     = req.headers.get("X-Input-Method", "manual"),
                client_ip        = logger.get_client_ip(req),
                country          = req.headers.get("X-Country"),
                city_geo         = req.headers.get("X-City-Geo"),
                session_id       = req.headers.get("X-Session-Id"),
            )
    except Exception:
        pass

    return result

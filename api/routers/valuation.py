from fastapi import APIRouter, Depends, HTTPException
from api.schemas.request import ValuationRequest
from api.schemas.response import ValuationResponse
from api.dependencies import get_artifacts
from models.explainability import explain_prediction, ModelArtifacts

router = APIRouter()

@router.post("/valuation", response_model=ValuationResponse)
async def valuation(
    request: ValuationRequest,
    artifacts: ModelArtifacts = Depends(get_artifacts)
):
    # Validar ciudad soportada
    if request.city not in ["Madrid", "Barcelona", "Valencia"]:
        raise HTTPException(
            status_code=400,
            detail=f"Ciudad no soportada: {request.city}. "
                   f"Opciones: Madrid, Barcelona, Valencia"
        )

    # Llamar al motor de predicción
    result = explain_prediction(
        listing=request.model_dump(),
        city=request.city,
        announced_price=request.announced_price,
        artifacts=artifacts,
    )

    return result
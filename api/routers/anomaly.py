from fastapi import APIRouter, Depends, HTTPException
from api.schemas.request import AnomalyRequest
from api.schemas.response import AnomalyResponse
from api.dependencies import get_artifacts
from models.anomaly_detection import detect_anomaly_raw, compute_train_stats
from models.explainability import ModelArtifacts

router = APIRouter()

@router.post("/anomaly", response_model=AnomalyResponse)
async def anomaly(
    request: AnomalyRequest,
    artifacts: ModelArtifacts = Depends(get_artifacts)
):
    if request.city not in ["Madrid", "Barcelona", "Valencia"]:
        raise HTTPException(
            status_code=400,
            detail=f"Ciudad no soportada: {request.city}"
        )

    train_stats = compute_train_stats(request.city)

    result = detect_anomaly_raw(
        listing=request.model_dump(),
        city=request.city,
        X_train_stats=train_stats,
    )

    return result
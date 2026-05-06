from pydantic import BaseModel
from typing import Optional

class ShapFactor(BaseModel):
    factor: str
    impact_sqm: float
    impact_total: int
    direction: str              # "sube_precio" | "baja_precio"

class ValuationResponse(BaseModel):
    city: str
    predicted_price_sqm: float  # precio justo estimado €/m²
    predicted_price_total: int  # precio justo total €
    announced_price: int        # precio anunciado €
    announced_price_sqm: float
    deviation_pct: float        # % desviación respecto al anunciado
    verdict: str                # "ganga" | "precio_justo" | "sobrevalorado"
    base_price_sqm: float       # precio base del modelo
    top_factors: list[ShapFactor]  # top 5 factores SHAP

class AnomalyFeature(BaseModel):
    feature: str
    label: str
    value: float
    mean: float
    z_score: float
    direction: str              # "muy_alto" | "muy_bajo"

class AnomalyResponse(BaseModel):
    is_anomaly: bool
    anomaly_score: float        # 0-100
    anomaly_level: str          # "normal" | "inusual" | "muy_inusual"
    anomalous_features: list[AnomalyFeature]
    interpretation: str
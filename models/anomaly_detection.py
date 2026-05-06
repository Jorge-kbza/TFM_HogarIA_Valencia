"""
anomaly_detector.py — Detección de inmuebles anómalos con Isolation Forest.

Responsabilidades:
- Entrenar un Isolation Forest por ciudad sobre el dataset de entrenamiento
- Detectar inmuebles con características inusuales para su mercado
- Calcular un anomaly score interpretable (0-100)
- Identificar qué características hacen al inmueble anómalo
- Exponer detect_anomaly() para la API

Input:  data/processed/X_train.csv
        data/models/scaler.pkl
Output: data/models/isolation_forest_{ciudad}.pkl
        detect_anomaly() → dict con score y factores anómalos
"""

from __future__ import annotations

import pickle
import sys
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
from loguru import logger
from sklearn.ensemble import IsolationForest

# ── Paths ─────────────────────────────────────────────────────────────────────

ROOT          = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT / "data" / "processed"
MODELS_DIR    = ROOT / "data" / "models"

# ── Logging ───────────────────────────────────────────────────────────────────

logger.remove()
logger.add(sys.stdout, format="{time:HH:mm:ss} | {level} | {message}", level="DEBUG")
logger.add(ROOT / "logs" / "anomaly_detector.log", rotation="10 MB", level="DEBUG")

# ── Configuración ─────────────────────────────────────────────────────────────

SUPPORTED_CITIES = ["Valencia"]
RANDOM_STATE     = 42

# Contamination: proporción esperada de anomalías en el mercado
# 5% es estándar — 1 de cada 20 inmuebles tiene características inusuales
CONTAMINATION = 0.05

# Features más relevantes para detectar anomalías
# Excluimos variables de zona (zone_cluster, zone_price_index) porque
# ya capturan la ubicación — nos interesa detectar anomalías en características
ANOMALY_FEATURES = [
    "sqm_built", "rooms", "bathrooms", "floor_num",
    "property_age", "building_floors", "building_units",
    "bath_room_ratio", "building_density", "extras_score",
    "amenity_id", "cadastral_quality", "distance_city_center",
    "distance_metro", "orientation_score",
]

# Etiquetas legibles para el usuario
FEATURE_LABELS = {
    "sqm_built":            "superficie en m²",
    "rooms":                "número de habitaciones",
    "bathrooms":            "número de baños",
    "floor_num":            "número de planta",
    "property_age":         "antigüedad del inmueble",
    "building_floors":      "plantas del edificio",
    "building_units":       "unidades del edificio",
    "bath_room_ratio":      "ratio baños/habitaciones",
    "building_density":     "densidad del edificio",
    "extras_score":         "puntuación de extras",
    "amenity_id":           "calidad de equipamiento",
    "cadastral_quality":    "calidad catastral",
    "distance_city_center": "distancia al centro",
    "distance_metro":       "distancia al metro",
    "orientation_score":    "orientación solar",
}


# ── Entrenamiento ─────────────────────────────────────────────────────────────

def train_isolation_forests() -> dict:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    # Leer datos SIN normalizar — Isolation Forest funciona mejor con escala real
    df = pd.read_csv(PROCESSED_DIR / "listings_clean.csv")
    logger.info(f"Dataset cargado: {len(df):,} filas")

    # Reconstruir city_label desde columna city (listings_clean aún la tiene)
    models = {}

    for city in SUPPORTED_CITIES:
        mask   = df["city"] == city
        X_city = df[mask].reset_index(drop=True)

        features_available = [f for f in ANOMALY_FEATURES if f in X_city.columns]
        X_features = X_city[features_available].fillna(X_city[features_available].median())

        logger.info(f"[{city}] Entrenando sobre {len(X_city):,} inmuebles "
                    f"con {len(features_available)} features (escala real)...")

        iso_forest = IsolationForest(
            n_estimators=200,
            contamination=CONTAMINATION,
            random_state=RANDOM_STATE,
            n_jobs=-1,
        )
        iso_forest.fit(X_features)

        predictions  = iso_forest.predict(X_features)
        n_anomalies  = (predictions == -1).sum()
        pct_anomalies = n_anomalies / len(X_features) * 100
        logger.info(f"[{city}] Anomalías en train: {n_anomalies:,} ({pct_anomalies:.1f}%)")

        model_path = MODELS_DIR / f"isolation_forest_{city.lower()}.pkl"
        with open(model_path, "wb") as f:
            pickle.dump({"model": iso_forest, "features": features_available}, f)

        logger.success(f"[{city}] Guardado en {model_path}")
        models[city] = iso_forest

    return models


# ── Detección ─────────────────────────────────────────────────────────────────

def load_isolation_forest(city: str) -> tuple:
    """Carga el Isolation Forest y la lista de features de una ciudad."""
    path = MODELS_DIR / f"isolation_forest_{city.lower()}.pkl"
    if not path.exists():
        raise FileNotFoundError(
            f"Modelo no encontrado: {path}. "
            "Ejecuta anomaly_detector.py primero."
        )
    with open(path, "rb") as f:
        data = pickle.load(f)
    return data["model"], data["features"]


def anomaly_score_to_percentile(decision_score: float) -> float:
    """
    Usa decision_function que devuelve:
    - Positivo → normal (más positivo = más normal)
    - Negativo → anómalo (más negativo = más anómalo)
    - 0 → umbral exacto
    
    Convertimos a 0-100 donde 100 = más anómalo.
    Clampamos entre -0.3 y +0.3 que es el rango típico.
    """
    clamped = max(-0.3, min(0.3, decision_score))
    # -0.3 → 100 anómalo, +0.3 → 0 normal
    normalized = (0.3 - clamped) / 0.6
    return round(normalized * 100, 1)


def identify_anomalous_features(
    X: pd.DataFrame,
    X_train_stats: dict,
    features: list[str],
) -> list[dict]:
    """
    Identifica qué características del inmueble son inusuales
    comparándolas con las estadísticas del mercado (media y std del train).

    Devuelve las features más desviadas de la norma — estas son las que
    hacen al inmueble anómalo.
    """
    anomalous = []

    for feature in features:
        if feature not in X.columns or feature not in X_train_stats:
            continue

        value = float(X[feature].iloc[0])
        stats = X_train_stats[feature]
        mean  = stats["mean"]
        std   = stats["std"]

        if std == 0:
            continue

        # Z-score: cuántas desviaciones estándar está del valor normal
        z_score = (value - mean) / std

        if abs(z_score) >= 1.5:  # umbral para considerar inusual
            anomalous.append({
                "feature":   feature,
                "label":     FEATURE_LABELS.get(feature, feature),
                "value":     round(value, 2),
                "mean":      round(mean, 2),
                "z_score":   round(z_score, 2),
                "direction": "muy_alto" if z_score > 0 else "muy_bajo",
            })

    # Ordenar por z-score absoluto — los más inusuales primero
    anomalous.sort(key=lambda x: abs(x["z_score"]), reverse=True)
    return anomalous[:5]  # top 5 características anómalas


_train_stats_cache: dict = {}

def compute_train_stats(city: str) -> dict:
    # Ruta absoluta desde la ubicación del archivo
    processed_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    df = pd.read_csv(processed_dir / "listings_clean.csv")
    mask = df["city"] == city
    X    = df[mask]
    stats = {}
    for feature in ANOMALY_FEATURES:
        if feature in X.columns:
            stats[feature] = {
                "mean": float(X[feature].mean()),
                "std":  float(X[feature].std()),
            }
    _train_stats_cache[city] = stats
    return stats

def detect_anomaly_raw(listing: dict, city: str, X_train_stats: dict = None) -> dict:
    """Detecta anomalías usando features en escala real (sin normalizar)."""
    iso_forest, features = load_isolation_forest(city)

    # Construir vector con valores reales del listing
    row = {}
    for f in features:
        val = listing.get(f)
        if val is None:
            val = X_train_stats[f]["mean"] if X_train_stats and f in X_train_stats else 0
        row[f] = float(val) if not isinstance(val, bool) else int(val)

    X = pd.DataFrame([row])

    prediction     = iso_forest.predict(X)[0]
    decision_score = float(iso_forest.decision_function(X)[0])
    score          = anomaly_score_to_percentile(decision_score)
    is_anomaly     = prediction == -1

    if decision_score > 0.1:
        level = "normal"
    elif decision_score > 0:
        level = "inusual"
    else:
        level = "muy_inusual"

    anomalous_features = []
    if X_train_stats:
        anomalous_features = identify_anomalous_features(X, X_train_stats, features)

    interpretation = {
        "normal":      "El inmueble tiene características típicas para su zona.",
        "inusual":     "El inmueble presenta algunas características inusuales. Se recomienda verificar los datos.",
        "muy_inusual": "El inmueble tiene características muy atípicas. Puede indicar un error en el anuncio o una situación especial.",
    }[level]

    return {
        "is_anomaly":         is_anomaly,
        "anomaly_score":      score,
        "anomaly_level":      level,
        "anomalous_features": anomalous_features,
        "interpretation":     interpretation,
    }


# ── Test rápido ───────────────────────────────────────────────────────────────

if __name__ == "__main__":

    # 1. Entrenar los modelos
    train_isolation_forests()

    # 2. Test con un inmueble normal
    logger.info("\nTest con inmueble normal...")
    from explainability import prepare_features, ModelArtifacts

    artifacts = ModelArtifacts.get()

    normal_listing = {
        "sqm_built":         80,
        "rooms":             3,
        "bathrooms":         2,
        "has_elevator":      True,
        "has_ac":            True,
        "has_terrace":       False,
        "has_parking":       False,
        "has_pool":          False,
        "has_doorman":       False,
        "has_garden":        False,
        "has_storage_room":  False,
        "has_wardrobe":      True,
        "is_duplex":         False,
        "is_studio":         False,
        "is_top_floor":      False,
        "year_built":        1995,
        "floor":             "3ª",
        "building_floors":   8,
        "building_units":    40,
        "amenity_id":        2,
        "cadastral_quality": 5,
        "orientation_south": True,
        "orientation_north": False,
        "orientation_east":  False,
        "orientation_west":  False,
        "built_type_1":      False,
        "built_type_2":      True,
        "built_type_3":      False,
        "latitude":          39.4699,
        "longitude":         -0.3763,
        "distance_metro":    0.3,
    }


    # Inmueble anómalo — 200m² con 1 habitación, algo no cuadra
    anomalous_listing = {**normal_listing,
        "sqm_built": 200,
        "rooms":     1,
        "bathrooms": 1,
    }
    
    city = "Valencia"
    train_stats = compute_train_stats(city)

    for label, listing in [("NORMAL", normal_listing), ("ANÓMALO", anomalous_listing)]:
        result = detect_anomaly_raw(listing, city, train_stats)

        print(f"\n{'═'*50}")
        print(f"  INMUEBLE {label}")
        print(f"{'═'*50}")
        print(f"  Score anomalía:  {result['anomaly_score']}/100")
        print(f"  Nivel:           {result['anomaly_level'].upper()}")
        print(f"  Es anómalo:      {result['is_anomaly']}")
        if result["anomalous_features"]:
            print(f"  Características inusuales:")
            for f in result["anomalous_features"]:
                print(f"    • {f['label']:30s} valor={f['value']} "
                      f"(media={f['mean']}, z={f['z_score']:+.1f})")
        print(f"  → {result['interpretation']}")
        print(f"{'═'*50}")

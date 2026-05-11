"""
feature_engineering.py — Construcción de variables para el modelo de Valencia.

Responsabilidades:
- Clustering geográfico para variable de zona (proxy de barrio)
- Features de interacción
- Normalización de variables numéricas
- Split train/test
- Guardar scaler y encoder para usarlos en producción

Input:  data/processed/listings_clean.csv
Output: data/processed/X_train.csv, X_test.csv, y_train.csv, y_test.csv
        data/models/scaler.pkl, zone_clusters.pkl, zone_price.pkl
"""

from __future__ import annotations

import sys
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from loguru import logger
from sklearn.cluster import KMeans
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

# ── Paths ─────────────────────────────────────────────────────────────────────

ROOT          = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT / "data" / "processed"
MODELS_DIR    = ROOT / "data" / "models"
INPUT_FILE    = PROCESSED_DIR / "listings_clean.csv"

# ── Logging ───────────────────────────────────────────────────────────────────

logger.remove()
logger.add(sys.stdout, format="{time:HH:mm:ss} | {level} | {message}", level="DEBUG")
logger.add(ROOT / "logs" / "etl_features.log", rotation="10 MB", level="DEBUG")

# ── Configuración ─────────────────────────────────────────────────────────────

N_ZONES      = 10      # zonas geográficas KMeans para Valencia
TEST_SIZE    = 0.2
RANDOM_STATE = 42

# Variables numéricas que se normalizarán con StandardScaler
NUMERIC_COLS = [
    # Features originales
    "sqm_built", "rooms", "bathrooms", "property_age",
    "building_floors", "building_units", "amenity_id",
    "cadastral_quality", "distance_city_center",
    "latitude", "longitude", "orientation_score",

    # Features Open Data Valencia (enricher.py)
    "dist_transporte_min_m",
    "n_transporte_500m",
    "n_metro_500m",
    "n_bus_500m",
    "n_bici_500m",
    "transport_score",
    "dist_colegio_min_m",
    "n_colegios_1km",
    "n_colegios_publicos_1km",
    "n_colegios_concert_1km",
    "dist_zona_verde_min_m",
    "m2_zona_verde_500m",
    "n_zonas_verdes_500m",
    "vul_ind_global",
    "vul_ind_economico",
    "vul_ind_demografico",
    "vul_ind_equipamiento",
    "n_arboles_protegidos_500m", "n_arboles_monumentales_500m", "dist_arbol_protegido_min_m",
]

TARGET = "price"


# ── Encoding de planta ────────────────────────────────────────────────────────

def encode_floor(df: pd.DataFrame) -> pd.DataFrame:
    """Convierte planta (string) a valor ordinal numérico."""
    def floor_to_int(val) -> int:
        if pd.isna(val):
            return 0
        val = str(val).strip()
        if val == "Bajo":    return 0
        if val == "Sótano":  return -1
        if val == "Ático":   return 15
        num = val.replace("ª", "").replace("º", "").strip()
        try:
            return int(num)
        except ValueError:
            return 0

    df["floor_num"] = df["floor"].apply(floor_to_int)
    df = df.drop(columns=["floor"])
    logger.debug("Floor encoding completado")
    return df


# ── Features de interacción ───────────────────────────────────────────────────

def build_interaction_features(df: pd.DataFrame) -> pd.DataFrame:
    """Construye variables de interacción para XGBoost."""

    df["sqm_x_quality"] = df["sqm_built"] * df["cadastral_quality"]

    df["extras_score"] = (
        df["has_ac"].astype(int)           * 2 +
        df["has_terrace"].astype(int)      * 3 +
        df["has_parking"].astype(int)      * 4 +
        df["has_storage_room"].astype(int) * 1 +
        df["has_wardrobe"].astype(int)     * 1 +
        df["has_pool"].astype(int)         * 3 +
        df["has_doorman"].astype(int)      * 2 +
        df["has_garden"].astype(int)       * 3 +
        df["has_elevator"].astype(int)     * 2
    )

    df["building_density"] = np.where(
        df["building_floors"] > 0,
        df["building_units"] / df["building_floors"],
        0,
    )

    df["bath_room_ratio"] = np.where(
        df["rooms"] > 0,
        df["bathrooms"] / df["rooms"],
        1,
    )

    logger.debug("Features de interacción creadas")
    return df


# ── Clustering geográfico ─────────────────────────────────────────────────────

def build_zone_clusters(
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, KMeans]:
    """
    KMeans sobre lat/lon — proxy de barrio para Valencia.
    Entrena solo con train, predice en ambos.
    """
    coords_train = X_train[["latitude", "longitude"]].values
    coords_test  = X_test[["latitude", "longitude"]].values

    logger.info(f"KMeans con {N_ZONES} zonas sobre {len(coords_train):,} inmuebles (train)")

    kmeans = KMeans(
        n_clusters=N_ZONES,
        random_state=RANDOM_STATE,
        n_init=10,
        max_iter=300,
    )

    X_train["zone_cluster"] = kmeans.fit_predict(coords_train)
    X_test["zone_cluster"]  = kmeans.predict(coords_test)

    logger.info(f"Zonas train: {sorted(X_train['zone_cluster'].unique())}")
    return X_train, X_test, kmeans


# ── Zone price index ──────────────────────────────────────────────────────────

def build_zone_price_index(
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_train: pd.Series,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    """
    Precio mediano por m² de cada zona — la feature más importante.
    Calculado solo con train para evitar data leakage.
    """
    train_df = X_train.copy()
    train_df["price_per_sqm"] = y_train.values / X_train["sqm_built"].values

    zone_price    = train_df.groupby("zone_cluster")["price_per_sqm"].median()
    global_median = float(train_df["price_per_sqm"].median())

    X_train["zone_price_index"] = X_train["zone_cluster"].map(zone_price).fillna(global_median)
    X_test["zone_price_index"]  = X_test["zone_cluster"].map(zone_price).fillna(global_median)

    logger.info(f"Zone price index — rango: "
                f"{zone_price.min():,.0f} - {zone_price.max():,.0f} €/m²")
    return X_train, X_test, zone_price


# ── Normalización ─────────────────────────────────────────────────────────────

def normalize_features(
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, StandardScaler]:
    """
    StandardScaler — fit solo en train para evitar data leakage.
    """
    num_cols = [c for c in NUMERIC_COLS + [
        "sqm_x_quality", "extras_score", "building_density",
        "bath_room_ratio", "zone_price_index", "floor_num", "zone_cluster"
    ] if c in X_train.columns]

    scaler = StandardScaler()
    X_train[num_cols] = scaler.fit_transform(X_train[num_cols])
    X_test[num_cols]  = scaler.transform(X_test[num_cols])

    logger.info(f"Normalización aplicada a {len(num_cols)} columnas")
    return X_train, X_test, scaler


# ── Split ─────────────────────────────────────────────────────────────────────

def split_dataset(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """Split train/test simple — solo Valencia, no necesita stratify por ciudad."""

    X = df.drop(columns=[
        TARGET, "price_per_sqm", "source_id", "source",
        "year", "quarter", "cadastral_year", "city",
        "codbarrio", "nombre_barrio", "vul_cat_global",
    ], errors="ignore")
    y = df[TARGET]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
    )

    X_train = X_train.reset_index(drop=True)
    X_test  = X_test.reset_index(drop=True)
    y_train = y_train.reset_index(drop=True)
    y_test  = y_test.reset_index(drop=True)

    logger.info(f"Split: {len(X_train):,} train / {len(X_test):,} test")
    logger.info(f"y_train — media: {y_train.mean():,.0f}€, mediana: {y_train.median():,.0f}€")
    return X_train, X_test, y_train, y_test


# ── Pipeline principal ────────────────────────────────────────────────────────

def run_feature_engineering() -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    logger.info("══════════════════════════════════════════")
    logger.info("  INICIO ETL — FEATURE ENGINEERING (Valencia)")
    logger.info("══════════════════════════════════════════")

    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(INPUT_FILE)
    logger.info(f"Dataset cargado: {len(df):,} filas, {len(df.columns)} columnas")

    # Transformaciones previas al split
    df = encode_floor(df)
    df = build_interaction_features(df)

    # Split
    X_train, X_test, y_train, y_test = split_dataset(df)

    # Clustering y zone price — después del split para evitar leakage
    X_train, X_test, kmeans      = build_zone_clusters(X_train, X_test)
    X_train, X_test, zone_price  = build_zone_price_index(X_train, X_test, y_train)

    # Normalización
    X_train, X_test, scaler = normalize_features(X_train, X_test)

    # Convertir booleanas a int
    bool_cols = X_train.select_dtypes(include=["bool", "object"]).columns.tolist()
    X_train[bool_cols] = X_train[bool_cols].astype(int)
    X_test[bool_cols]  = X_test[bool_cols].astype(int)
    if bool_cols:
        logger.debug(f"Columnas bool→int: {bool_cols}")

    logger.info(f"Features finales: {len(X_train.columns)}")
    logger.info(f"Columnas: {list(X_train.columns)}")

    # Guardar
    X_train.to_csv(PROCESSED_DIR / "X_train.csv", index=False)
    X_test.to_csv(PROCESSED_DIR  / "X_test.csv",  index=False)
    y_train.to_csv(PROCESSED_DIR / "y_train.csv", index=False)
    y_test.to_csv(PROCESSED_DIR  / "y_test.csv",  index=False)

    with open(MODELS_DIR / "scaler.pkl",        "wb") as f: pickle.dump(scaler,      f)
    with open(MODELS_DIR / "zone_clusters.pkl", "wb") as f: pickle.dump(kmeans,       f)
    with open(MODELS_DIR / "zone_price.pkl",    "wb") as f: pickle.dump(zone_price,   f)

    logger.success(f"Feature engineering completado — archivos en {PROCESSED_DIR}")
    return X_train, X_test, y_train, y_test


if __name__ == "__main__":
    run_feature_engineering()
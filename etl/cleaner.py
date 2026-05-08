"""
cleaner.py — Limpieza y normalización del dataset idealista18.

Responsabilidades:
- Cargar los CSVs crudos de Madrid, Barcelona y Valencia
- Limpiar valores nulos, outliers y datos inconsistentes
- Renombrar columnas al schema de shared/models.py
- Añadir columna 'city' y 'source'
- Exportar un CSV limpio y unificado listo para feature_engineering.py

Input:  data/raw/idealista18/*.csv
Output: data/processed/listings_clean.csv
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from loguru import logger

from etl.enricher import enrich_dataset

# ── Paths ─────────────────────────────────────────────────────────────────────

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "idealista18"
PROCESSED_DIR = ROOT / "data" / "processed"
OUTPUT_FILE = PROCESSED_DIR / "listings_clean.csv"

# ── Logging ───────────────────────────────────────────────────────────────────

logger.remove()
logger.add(sys.stdout, format="{time:HH:mm:ss} | {level} | {message}", level="DEBUG")
logger.add(ROOT / "logs" / "etl_cleaner.log", rotation="10 MB", level="DEBUG")

# ── Mapeo de columnas idealista18 → schema compartido ─────────────────────────
# Columnas de idealista18 → nombre en shared/models.py

COLUMN_MAP = {
    "ASSETID":                      "source_id",
    "PERIOD":                       "period",           # 201801-201804 — se parsea aparte
    "PRICE":                        "price",
    "UNITPRICE":                    "price_per_sqm",
    "CONSTRUCTEDAREA":              "sqm_built",
    "ROOMNUMBER":                   "rooms",
    "BATHNUMBER":                   "bathrooms",
    "HASTERRACE":                   "has_terrace",
    "HASLIFT":                      "has_elevator",
    "HASAIRCONDITIONING":           "has_ac",
    "AMENITYID":                    "amenity_id",       # 1=básico, 2=normal, 3=bueno, 4=muy bueno
    "HASPARKINGSPACE":              "has_parking",
    "ISPARKINGSPACEINCLUDEDINPRICE":"parking_included",
    "PARKINGSPACEPRICE":            "parking_price",
    "HASNORTHORIENTATION":          "orientation_north",
    "HASSOUTHORIENTATION":          "orientation_south",
    "HASEASTORIENTATION":           "orientation_east",
    "HASWESTORIENTATION":           "orientation_west",
    "HASBOXROOM":                   "has_storage_room",
    "HASWARDROBE":                  "has_wardrobe",
    "HASSWIMMINGPOOL":              "has_pool",
    "HASDOORMAN":                   "has_doorman",
    "HASGARDEN":                    "has_garden",
    "ISDUPLEX":                     "is_duplex",
    "ISSTUDIO":                     "is_studio",
    "ISINTOPFLOOR":                 "is_top_floor",
    "CONSTRUCTIONYEAR":             "year_built",
    "FLOORCLEAN":                   "floor_number",     # número entero de planta
    "FLATLOCATIONID":               "neighborhood_id",
    "CADCONSTRUCTIONYEAR":          "cadastral_year",
    "CADMAXBUILDINGFLOOR":          "building_floors",
    "CADDWELLINGCOUNT":             "building_units",
    "CADASTRALQUALITYID":           "cadastral_quality",  # 1-9
    "BUILTTYPEID_1":                "built_type_1",      # dummy tipo constructivo
    "BUILTTYPEID_2":                "built_type_2",
    "BUILTTYPEID_3":                "built_type_3",
    "DISTANCE_TO_CITY_CENTER":      "distance_city_center",  # km
    "DISTANCE_TO_METRO":            "distance_metro",         # km
    "DISTANCE_TO_CASTELLANA":       "distance_main_road",     # km (Castellana/Diagonal/Blasco)
    "LONGITUDE":                    "longitude",
    "LATITUDE":                     "latitude",
}

# Ciudades a procesar con su nombre normalizado
CITIES = {
    "Valencia_Sale.csv":  "Valencia",
}

# ── Umbrales de limpieza ──────────────────────────────────────────────────────

PRICE_MIN = 30_000       # € — descartamos por debajo (garajes sueltos, errores)
PRICE_MAX = 5_000_000    # € — descartamos por encima (outliers extremos)
SQM_MIN = 15             # m² — mínimo realista (estudio muy pequeño)
SQM_MAX = 1_000          # m² — máximo realista
ROOMS_MAX = 15           # habitaciones máximo realista
BATHROOMS_MAX = 10       # baños máximo realista
YEAR_BUILT_MIN = 1800    # año mínimo realista
YEAR_BUILT_MAX = 2019    # año máximo (dataset es de 2018)


# ── Funciones de limpieza ─────────────────────────────────────────────────────

def load_city(filename: str, city: str) -> pd.DataFrame:
    """Carga un CSV de ciudad y añade columnas de metadatos."""
    filepath = RAW_DIR / filename
    if not filepath.exists():
        raise FileNotFoundError(f"No se encontró: {filepath}")

    df = pd.read_csv(filepath)
    df["city"] = city
    df["source"] = "idealista"
    logger.info(f"[{city}] Cargado: {len(df):,} filas, {len(df.columns)} columnas")
    return df


def rename_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Renombra columnas de idealista18 al schema compartido."""
    # Solo renombrar las que existen en el dataframe
    cols_to_rename = {k: v for k, v in COLUMN_MAP.items() if k in df.columns}
    df = df.rename(columns=cols_to_rename)

    # Columnas que no estaban en el mapeo — las registramos y descartamos
    extra_cols = [c for c in df.columns if c not in cols_to_rename.values()
                  and c not in ("city", "source")]
    if extra_cols:
        logger.debug(f"Columnas extra descartadas: {extra_cols}")

    return df


def parse_period(df: pd.DataFrame) -> pd.DataFrame:
    """
    Convierte PERIOD (201803) en year (2018) y quarter (3).
    Útil para el modelo LSTM de tendencias temporales.
    """
    if "period" not in df.columns:
        return df

    df["year"] = df["period"].astype(str).str[:4].astype(int)
    df["quarter"] = df["period"].astype(str).str[4:].astype(int)
    df = df.drop(columns=["period"])
    return df


def derive_orientation(df: pd.DataFrame) -> pd.DataFrame:
    """
    Convierte las 4 columnas booleanas de orientación en una sola columna categórica.
    Si tiene múltiples orientaciones, toma la principal (sur > este > oeste > norte).
    Si no tiene ninguna, queda como None.
    """
    orientation_cols = ["orientation_north", "orientation_south",
                        "orientation_east", "orientation_west"]

    if not all(c in df.columns for c in orientation_cols):
        return df

    def get_orientation(row):
        # Prioridad: sur (más valorado) > este > oeste > norte
        if row.get("orientation_south", 0) == 1:
            return "south"
        if row.get("orientation_east", 0) == 1:
            return "east"
        if row.get("orientation_west", 0) == 1:
            return "west"
        if row.get("orientation_north", 0) == 1:
            return "north"
        return None

    df["orientation"] = df.apply(get_orientation, axis=1)

    # Mantener las columnas booleanas originales — útiles para el modelo
    return df


def clean_price(df: pd.DataFrame) -> pd.DataFrame:
    """Filtra precios fuera de rango y elimina nulos."""
    before = len(df)
    df = df.dropna(subset=["price"])
    df = df[df["price"] >= PRICE_MIN]
    df = df[df["price"] <= PRICE_MAX]
    df["price"] = df["price"].astype(int)
    after = len(df)
    logger.debug(f"Limpieza precio: {before - after:,} filas eliminadas")
    return df


def clean_sqm(df: pd.DataFrame) -> pd.DataFrame:
    """Filtra superficies fuera de rango."""
    before = len(df)
    df = df.dropna(subset=["sqm_built"])
    df = df[df["sqm_built"] >= SQM_MIN]
    df = df[df["sqm_built"] <= SQM_MAX]
    df["sqm_built"] = df["sqm_built"].astype(int)
    after = len(df)
    logger.debug(f"Limpieza m²: {before - after:,} filas eliminadas")
    return df


def clean_rooms(df: pd.DataFrame) -> pd.DataFrame:
    """Limpia habitaciones y baños."""
    df["rooms"] = df["rooms"].clip(0, ROOMS_MAX).fillna(0).astype(int)
    df["bathrooms"] = df["bathrooms"].clip(1, BATHROOMS_MAX).fillna(1).astype(int)
    return df


def clean_year_built(df: pd.DataFrame) -> pd.DataFrame:
    """Limpia año de construcción — valores fuera de rango a None."""
    if "year_built" not in df.columns:
        return df

    df["year_built"] = pd.to_numeric(df["year_built"], errors="coerce")
    mask = (df["year_built"] >= YEAR_BUILT_MIN) & (df["year_built"] <= YEAR_BUILT_MAX)
    df.loc[~mask, "year_built"] = np.nan
    df["year_built"] = df["year_built"].astype("Int64")  # Int64 soporta NaN
    return df


def clean_floor(df: pd.DataFrame) -> pd.DataFrame:
    """
    Limpia la planta. En idealista18 viene como entero (0=bajo, 1=1ª...).
    Convertimos a string legible para consistencia con el schema.
    """
    if "floor_number" not in df.columns:
        return df

    df["floor_number"] = pd.to_numeric(df["floor_number"], errors="coerce")

    def floor_to_str(val):
        if pd.isna(val):
            return None
        val = int(val)
        if val == 0:
            return "Bajo"
        if val == -1:
            return "Sótano"
        return f"{val}ª"

    df["floor"] = df["floor_number"].apply(floor_to_str)
    df = df.drop(columns=["floor_number"])
    return df


def clean_booleans(df: pd.DataFrame) -> pd.DataFrame:
    """
    Convierte todas las columnas booleanas del dataset a bool.
    En idealista18 vienen como 0/1 enteros.
    """
    bool_cols = [
        "has_terrace", "has_elevator", "has_ac", "has_parking",
        "parking_included", "orientation_north", "orientation_south",
        "orientation_east", "orientation_west", "has_storage_room",
        "has_wardrobe", "has_pool", "has_doorman", "has_garden",
        "is_duplex", "is_studio", "is_top_floor",
        "built_type_1", "built_type_2", "built_type_3",
    ]
    for col in bool_cols:
        if col in df.columns:
            df[col] = df[col].fillna(0).astype(bool)
    return df


def clean_distances(df: pd.DataFrame) -> pd.DataFrame:
    """
    Limpia las distancias — valores negativos o extremos a NaN.
    Las distancias están en km.
    """
    dist_cols = ["distance_city_center", "distance_metro", "distance_main_road"]
    for col in dist_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            df.loc[df[col] < 0, col] = np.nan
            df.loc[df[col] > 100, col] = np.nan  # >100km es claramente un error
    return df


def clean_cadastral(df: pd.DataFrame) -> pd.DataFrame:
    """Limpia variables del catastro."""
    if "cadastral_quality" in df.columns:
        # Calidad catastral: 1-9, entero
        df["cadastral_quality"] = pd.to_numeric(df["cadastral_quality"], errors="coerce")
        df.loc[~df["cadastral_quality"].between(1, 9), "cadastral_quality"] = np.nan
        df["cadastral_quality"] = df["cadastral_quality"].astype("Int64")

    if "building_floors" in df.columns:
        df["building_floors"] = pd.to_numeric(df["building_floors"], errors="coerce")
        df.loc[df["building_floors"] < 1, "building_floors"] = np.nan
        df.loc[df["building_floors"] > 50, "building_floors"] = np.nan
        df["building_floors"] = df["building_floors"].astype("Int64")

    if "building_units" in df.columns:
        df["building_units"] = pd.to_numeric(df["building_units"], errors="coerce")
        df.loc[df["building_units"] < 1, "building_units"] = np.nan
        df["building_units"] = df["building_units"].astype("Int64")

    return df


def add_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Añade features derivadas útiles para el modelo que se pueden calcular
    en limpieza antes del feature engineering completo.
    """
    # Precio por m² — recalculado para consistencia aunque ya viene en el dataset
    df["price_per_sqm"] = (df["price"] / df["sqm_built"]).round(2)

    # Antigüedad del inmueble en 2018 (año del dataset)
    df["property_age"] = np.where(
        df["year_built"].notna(),
        2018 - df["year_built"].astype(float),
        np.nan,
    )

    # Flag de inmueble nuevo (construido en los últimos 5 años respecto a 2018)
    df["is_new_construction"] = df["year_built"].apply(
        lambda y: bool(pd.notna(y) and int(y) >= 2013)
    )

    return df


def remove_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """
    Elimina duplicados. En idealista18 el mismo inmueble puede aparecer
    en varios trimestres — nos quedamos con la última aparición.
    """
    before = len(df)
    df = df.sort_values("year", ascending=False) if "year" in df.columns else df
    df = df.drop_duplicates(subset=["source_id"], keep="first")
    after = len(df)
    logger.debug(f"Duplicados eliminados: {before - after:,}")
    return df


def select_final_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Selecciona y ordena las columnas finales del dataset limpio.
    Solo columnas que usaremos en el ETL y los modelos.
    """
    final_cols = [
        # Identificación
        "source_id", "source", "city", "year", "quarter",

        # Target variable
        "price", "price_per_sqm",

        # Superficie
        "sqm_built",

        # Distribución
        "rooms", "bathrooms",

        # Edificio
        "floor", "has_elevator", "year_built", "property_age",
        "is_new_construction", "building_floors", "building_units",

        # Extras booleanos
        "has_ac", "has_terrace", "has_parking", "parking_included",
        "has_storage_room", "has_wardrobe", "has_pool",
        "has_doorman", "has_garden", "is_duplex", "is_studio", "is_top_floor",

        # Orientación
        "orientation", "orientation_north", "orientation_south",
        "orientation_east", "orientation_west",

        # Calidad
        "amenity_id", "cadastral_quality", "cadastral_year",
        "built_type_1", "built_type_2", "built_type_3",

        # Ubicación
        "neighborhood_id", "latitude", "longitude",
        "distance_city_center", "distance_metro", "distance_main_road",
    ]

    # Solo incluir columnas que existen en el dataframe
    cols = [c for c in final_cols if c in df.columns]
    missing = [c for c in final_cols if c not in df.columns]
    if missing:
        logger.warning(f"Columnas esperadas no encontradas: {missing}")

    return df[cols]


# ── Pipeline principal ────────────────────────────────────────────────────────

def run_cleaner() -> pd.DataFrame:
    """
    Ejecuta el pipeline completo de limpieza.
    Carga los 3 CSVs, limpia, unifica y guarda el resultado.
    """
    logger.info("══════════════════════════════════════════")
    logger.info("  INICIO ETL — CLEANER")
    logger.info("══════════════════════════════════════════")

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    (ROOT / "logs").mkdir(exist_ok=True)

    # ── Carga ────────────────────────────────────────────────────────────────
    dfs = []
    for filename, city in CITIES.items():
        df = load_city(filename, city)
        dfs.append(df)

    df = pd.concat(dfs, ignore_index=True)
    logger.info(f"Dataset unificado: {len(df):,} filas totales")

    # ── Transformaciones ─────────────────────────────────────────────────────
    df = rename_columns(df)
    df = parse_period(df)
    df = derive_orientation(df)
    df = clean_price(df)
    df = clean_sqm(df)
    df = clean_rooms(df)
    df = clean_year_built(df)
    df = clean_floor(df)
    df = clean_booleans(df)
    df = clean_distances(df)
    df = clean_cadastral(df)
    df = add_derived_features(df)
    df = remove_duplicates(df)
    df = select_final_columns(df)
    df = sanity_null(df)
    
    # ── Enriqucimiento ───────────────────────────────────────────────────────
    df = enrich_dataset(df)
    
    # ── Resumen ───────────────────────────────────────────────────────────────
    logger.info("══════════════════════════════════════════")
    logger.info(f"  Filas finales:    {len(df):,}")
    logger.info(f"  Columnas:         {len(df.columns)}")
    logger.info(f"  Ciudades:         {df['city'].value_counts().to_dict()}")
    logger.info(f"  Precio medio:     {df['price'].mean():,.0f} €")
    logger.info(f"  Precio/m² medio:  {df['price_per_sqm'].mean():,.0f} €/m²")
    logger.info(f"  m² medios:        {df['sqm_built'].mean():,.0f} m²")
    logger.info(f"  Nulos por columna:")
    nulls = df.isnull().sum()
    nulls = nulls[nulls > 0]
    for col, n in nulls.items():
        logger.info(f"    {col}: {n:,} ({n/len(df)*100:.1f}%)")
    logger.info("══════════════════════════════════════════")

    # ── Guardar ───────────────────────────────────────────────────────────────
    df.to_csv(OUTPUT_FILE, index=False)
    logger.success(f"Dataset limpio guardado en: {OUTPUT_FILE}")

    return df


CITY_CENTERS = {
        "Valencia":  (39.4699, -0.3763),
    }


def sanity_null(df: pd.DataFrame) -> None:
    df = fill_distances(df)
    print('Len df : ', len(df))
    df["year_built"] = df["year_built"].fillna(df["cadastral_year"])
    df["property_age"] = 2018 - df["year_built"]
    df = encode_orientation(df)
    df.dropna(subset=['floor', 'building_floors', 'cadastral_quality', 'distance_metro'], inplace=True)
    df.drop(columns=['orientation_north', 'orientation_south', 'orientation_east', 'orientation_west', 'neighborhood_id'], inplace=True)

    print('Len df : ', len(df))
    print(df.isnull().sum() *100 / len(df))

    return df


def encode_orientation(df: pd.DataFrame) -> pd.DataFrame:
    """
    Elimina orientation categórica (50% nulos, redundante).
    Crea orientation_score: valor ordinal del beneficio comercial de la orientación.
    Sur=3, Este=2, Oeste=1, Norte=0, Sin orientación=0
    Los pisos esquineros suman todas las orientaciones que tienen.
    """
    df = df.drop(columns=["orientation"], errors="ignore")

    df["orientation_score"] = (
        df["orientation_south"].astype(int) * 3 +
        df["orientation_east"].astype(int)  * 2 +
        df["orientation_west"].astype(int)  * 1 +
        df["orientation_north"].astype(int) * 0
    )

    return df

def haversine_vectorized(lat1: np.ndarray, lon1: np.ndarray,
                          lat2: float, lon2: float) -> np.ndarray:
    """Calcula distancia haversine vectorizada (array vs punto fijo). Devuelve km."""
    R = 6371.0
    dlat = np.radians(lat2 - lat1)
    dlon = np.radians(lon2 - lon1)
    a = (np.sin(dlat / 2) ** 2
         + np.cos(np.radians(lat1)) * np.cos(np.radians(lat2)) * np.sin(dlon / 2) ** 2)
    return R * 2 * np.arctan2(np.sqrt(a), np.sqrt(1 - a))


def fill_distances(df: pd.DataFrame) -> pd.DataFrame:
    """
    Recalcula distance_city_center donde sea nulo usando lat/lon + haversine.
    Elimina distance_main_road (49% nulos, sustituida por distance_city_center).
    """
    for city, (city_lat, city_lon) in CITY_CENTERS.items():
        mask = (df["city"] == city) & df["distance_city_center"].isna()
        if mask.any():
            df.loc[mask, "distance_city_center"] = haversine_vectorized(
                df.loc[mask, "latitude"].values,
                df.loc[mask, "longitude"].values,
                city_lat, city_lon,
            )

    df = df.drop(columns=["distance_main_road"], errors="ignore")
    return df


if __name__ == "__main__":
    df = run_cleaner()

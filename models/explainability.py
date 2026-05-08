"""
explainability.py — Explicabilidad de predicciones con SHAP values.

Responsabilidades:
- Cargar los modelos XGBoost entrenados por ciudad
- Calcular SHAP values para cualquier inmueble
- Generar explicaciones estructuradas listas para el LLM
- Generar gráficas de importancia global (para memoria del TFM)
- Exponer función explain_prediction() para la API

Input:  data/models/xgboost_{ciudad}.pkl
        data/models/scaler.pkl
        data/models/zone_clusters.pkl
        data/models/zone_price.pkl
Output: explain_prediction() → dict con predicción + explicación
        data/reports/shap_summary_{ciudad}.png  (gráficas TFM)
"""

from __future__ import annotations

import pickle
import sys
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import shap
from loguru import logger
from etl.enricher import enrich_single

# ── Paths ─────────────────────────────────────────────────────────────────────

ROOT        = Path(__file__).resolve().parent.parent
MODELS_DIR  = ROOT / "data" / "models"
REPORTS_DIR = ROOT / "data" / "reports"

# ── Logging ───────────────────────────────────────────────────────────────────

logger.remove()
logger.add(sys.stdout, format="{time:HH:mm:ss} | {level} | {message}", level="DEBUG")

# ── Ciudades soportadas ───────────────────────────────────────────────────────

SUPPORTED_CITIES = ["Valencia"]

# Etiquetas legibles para el usuario final de cada feature
# El LLM recibe estas etiquetas, no los nombres técnicos
FEATURE_LABELS = {
    "sqm_built":            "superficie en m²",
    "rooms":                "número de habitaciones",
    "bathrooms":            "número de baños",
    "has_elevator":         "ascensor",
    "year_built":           "año de construcción",
    "property_age":         "antigüedad del inmueble",
    "is_new_construction":  "obra nueva",
    "building_floors":      "plantas del edificio",
    "building_units":       "unidades del edificio",
    "has_ac":               "aire acondicionado",
    "has_terrace":          "terraza",
    "has_parking":          "parking",
    "parking_included":     "parking incluido en precio",
    "has_storage_room":     "trastero",
    "has_wardrobe":         "armarios empotrados",
    "has_pool":             "piscina",
    "has_doorman":          "portero",
    "has_garden":           "jardín",
    "is_duplex":            "dúplex",
    "is_studio":            "estudio",
    "is_top_floor":         "última planta",
    "amenity_id":           "calidad de equipamiento",
    "cadastral_quality":    "calidad catastral del edificio",
    "built_type_1":         "tipo constructivo 1",
    "built_type_2":         "tipo constructivo 2",
    "built_type_3":         "tipo constructivo 3",
    "latitude":             "latitud (ubicación norte-sur)",
    "longitude":            "longitud (ubicación este-oeste)",
    "distance_city_center": "distancia al centro de la ciudad",
    "distance_metro":       "distancia al metro",
    "orientation_score":    "orientación solar",
    "floor_num":            "número de planta",
    "sqm_x_quality":        "superficie × calidad constructiva",
    "extras_score":         "puntuación de extras del inmueble",
    "building_density":     "densidad del edificio",
    "bath_room_ratio":      "ratio baños/habitaciones",
    "zone_cluster":         "cluster de zona geográfica",
    "zone_price_index":     "precio medio por m² de la zona",
    "dist_transporte_min_m":     "distancia a transporte más cercano",
    "n_transporte_500m":         "paradas de transporte en 500m",
    "n_metro_500m":              "paradas de metro en 500m",
    "n_bus_500m":                "paradas de autobús en 500m",
    "n_bici_500m":               "estaciones Valenbisi en 500m",
    "transport_score":           "score de transporte público",
    "dist_colegio_min_m":        "distancia al colegio más cercano",
    "n_colegios_1km":            "colegios en 1km",
    "n_colegios_publicos_1km":   "colegios públicos en 1km",
    "n_colegios_concert_1km":    "colegios concertados en 1km",
    "dist_zona_verde_min_m":     "distancia a zona verde más cercana",
    "m2_zona_verde_500m":        "m² de zona verde en 500m",
    "n_zonas_verdes_500m":       "zonas verdes en 500m",
    "vul_ind_global":            "índice vulnerabilidad del barrio",
    "vul_ind_economico":         "vulnerabilidad económica del barrio",
    "vul_ind_demografico":       "vulnerabilidad demográfica del barrio",
    "vul_ind_equipamiento":      "vulnerabilidad de equipamiento del barrio",
}


# ── Carga de artefactos ───────────────────────────────────────────────────────

class ModelArtifacts:
    """
    Contenedor de todos los artefactos necesarios para la predicción.
    Se carga una sola vez y se reutiliza en todas las peticiones — patrón singleton.
    """
    _instance: Optional["ModelArtifacts"] = None

    def __init__(self):
        logger.info("Cargando artefactos del modelo...")

        self.models: dict = {}
        for city in SUPPORTED_CITIES:
            path = MODELS_DIR / f"xgboost_{city.lower()}.pkl"
            if not path.exists():
                raise FileNotFoundError(
                    f"Modelo no encontrado: {path}. "
                    "Ejecuta train_xgboost.py primero."
                )
            with open(path, "rb") as f:
                self.models[city] = pickle.load(f)
            logger.info(f"Modelo {city} cargado")

        with open(MODELS_DIR / "scaler.pkl", "rb") as f:
            self.scaler = pickle.load(f)

        with open(MODELS_DIR / "zone_clusters.pkl", "rb") as f:
            self.zone_clusters = pickle.load(f)

        with open(MODELS_DIR / "zone_price.pkl", "rb") as f:
            self.zone_price = pickle.load(f)

        # Explainers SHAP — uno por ciudad, TreeExplainer es el más eficiente para XGBoost
        self.explainers: dict = {}
        for city, model in self.models.items():
            self.explainers[city] = shap.TreeExplainer(model)
            logger.info(f"SHAP explainer {city} inicializado")

        logger.success("Todos los artefactos cargados correctamente")

    @classmethod
    def get(cls) -> "ModelArtifacts":
        """Singleton — carga los artefactos solo una vez."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance


# ── Preparación de features ───────────────────────────────────────────────────

def prepare_features(listing: dict, city: str, artifacts: ModelArtifacts) -> pd.DataFrame:
    lat = listing.get("latitude")
    lon = listing.get("longitude")
    if lat is None or lon is None:
        raise ValueError("El inmueble debe tener latitud y longitud")

    # ── Zona geográfica ───────────────────────────────────────────────────────
    kmeans = artifacts.zone_clusters
    zone_cluster     = int(kmeans.predict(np.array([[lat, lon]]))[0])
    global_median    = float(artifacts.zone_price.median())
    zone_price_index = float(artifacts.zone_price.get(zone_cluster, global_median))

    # ── Features base ─────────────────────────────────────────────────────────
    sqm_built         = listing.get("sqm_built", 0)
    cadastral_quality = listing.get("cadastral_quality") or 5
    rooms             = listing.get("rooms", 1)
    bathrooms         = listing.get("bathrooms", 1)
    building_floors   = listing.get("building_floors") or 3
    building_units    = listing.get("building_units") or 10

    sqm_x_quality    = sqm_built * cadastral_quality
    extras_score = (
        int(listing.get("has_ac",           False)) * 2 +
        int(listing.get("has_terrace",      False)) * 3 +
        int(listing.get("has_parking",      False)) * 4 +
        int(listing.get("has_storage_room", False)) * 1 +
        int(listing.get("has_wardrobe",     False)) * 1 +
        int(listing.get("has_pool",         False)) * 3 +
        int(listing.get("has_doorman",      False)) * 2 +
        int(listing.get("has_garden",       False)) * 3 +
        int(listing.get("has_elevator",     False)) * 2
    )
    building_density = building_units / building_floors if building_floors > 0 else 0
    bath_room_ratio  = bathrooms / rooms if rooms > 0 else 1

    orientation_score = (
        int(listing.get("orientation_south", False)) * 3 +
        int(listing.get("orientation_east",  False)) * 2 +
        int(listing.get("orientation_west",  False)) * 1
    )

    floor_str = listing.get("floor", "Bajo") or "Bajo"
    floor_map = {"Bajo": 0, "Sótano": -1, "Ático": 15}
    if floor_str in floor_map:
        floor_num = floor_map[floor_str]
    else:
        try:
            floor_num = int(floor_str.replace("ª", "").replace("º", "").strip())
        except (ValueError, AttributeError):
            floor_num = 0

    from math import radians, sin, cos, sqrt, atan2
    def haversine(la1, lo1, la2, lo2):
        R = 6371.0
        dlat, dlon = radians(la2-la1), radians(lo2-lo1)
        a = sin(dlat/2)**2 + cos(radians(la1))*cos(radians(la2))*sin(dlon/2)**2
        return R * 2 * atan2(sqrt(a), sqrt(1-a))

    distance_city_center = haversine(lat, lon, 39.4699, -0.3763)

    year_built          = listing.get("year_built") or listing.get("cadastral_year") or 1980
    property_age        = 2018 - int(year_built)
    is_new_construction = int(year_built >= 2013)

    # ── Features Open Data (enricher) ────────────────────────────────────────
    enriched = enrich_single(lat, lon)

    features = {
        "sqm_built":                  sqm_built,
        "rooms":                      rooms,
        "bathrooms":                  bathrooms,
        "has_elevator":               int(listing.get("has_elevator",     False) or False),
        "year_built":                 int(year_built),
        "property_age":               property_age,
        "is_new_construction":        is_new_construction,
        "building_floors":            building_floors,
        "building_units":             building_units,
        "has_ac":                     int(listing.get("has_ac",           False) or False),
        "has_terrace":                int(listing.get("has_terrace",      False) or False),
        "has_parking":                int(listing.get("has_parking",      False) or False),
        "parking_included":           int(listing.get("parking_included", False) or False),
        "has_storage_room":           int(listing.get("has_storage_room", False) or False),
        "has_wardrobe":               int(listing.get("has_wardrobe",     False) or False),
        "has_pool":                   int(listing.get("has_pool",         False) or False),
        "has_doorman":                int(listing.get("has_doorman",      False) or False),
        "has_garden":                 int(listing.get("has_garden",       False) or False),
        "is_duplex":                  int(listing.get("is_duplex",        False) or False),
        "is_studio":                  int(listing.get("is_studio",        False) or False),
        "is_top_floor":               int(listing.get("is_top_floor",     False) or False),
        "amenity_id":                 listing.get("amenity_id", 2),
        "cadastral_quality":          cadastral_quality,
        "built_type_1":               int(listing.get("built_type_1",     False) or False),
        "built_type_2":               int(listing.get("built_type_2",     False) or False),
        "built_type_3":               int(listing.get("built_type_3",     False) or False),
        "latitude":                   lat,
        "longitude":                  lon,
        "distance_city_center":       distance_city_center,
        "orientation_score":          orientation_score,
        # Open Data
        "dist_transporte_min_m":      enriched["dist_transporte_min_m"],
        "n_transporte_500m":          enriched["n_transporte_500m"],
        "n_metro_500m":               enriched["n_metro_500m"],
        "n_bus_500m":                 enriched["n_bus_500m"],
        "n_bici_500m":                enriched["n_bici_500m"],
        "transport_score":            enriched["transport_score"],
        "dist_colegio_min_m":         enriched["dist_colegio_min_m"],
        "n_colegios_1km":             enriched["n_colegios_1km"],
        "n_colegios_publicos_1km":    enriched["n_colegios_publicos_1km"],
        "n_colegios_concert_1km":     enriched["n_colegios_concert_1km"],
        "dist_zona_verde_min_m":      enriched["dist_zona_verde_min_m"],
        "m2_zona_verde_500m":         enriched["m2_zona_verde_500m"],
        "n_zonas_verdes_500m":        enriched["n_zonas_verdes_500m"],
        "vul_ind_global":             enriched["vul_ind_global"],
        "vul_ind_economico":          enriched["vul_ind_economico"],
        "vul_ind_demografico":        enriched["vul_ind_demografico"],
        "vul_ind_equipamiento":       enriched["vul_ind_equipamiento"],
        # Interacción
        "floor_num":                  floor_num,
        "sqm_x_quality":              sqm_x_quality,
        "extras_score":               extras_score,
        "building_density":           building_density,
        "bath_room_ratio":            bath_room_ratio,
        "zone_cluster":               zone_cluster,
        "zone_price_index":           zone_price_index,
    }

    df = pd.DataFrame([features])

    NUMERIC_COLS = [
        "sqm_built", "rooms", "bathrooms", "property_age",
        "building_floors", "building_units", "amenity_id",
        "cadastral_quality", "distance_city_center",
        "latitude", "longitude", "orientation_score",
        "dist_transporte_min_m", "n_transporte_500m", "n_metro_500m",
        "n_bus_500m", "n_bici_500m", "transport_score",
        "dist_colegio_min_m", "n_colegios_1km",
        "n_colegios_publicos_1km", "n_colegios_concert_1km",
        "dist_zona_verde_min_m", "m2_zona_verde_500m", "n_zonas_verdes_500m",
        "vul_ind_global", "vul_ind_economico", "vul_ind_demografico", "vul_ind_equipamiento",
        "sqm_x_quality", "extras_score", "building_density",
        "bath_room_ratio", "zone_price_index", "floor_num", "zone_cluster",
    ]
    num_cols = [c for c in NUMERIC_COLS if c in df.columns]
    df[num_cols] = artifacts.scaler.transform(df[num_cols])

    return df


# ── Predicción y explicación ──────────────────────────────────────────────────
# Factor de recalibración IPV del INE — Q3 2024 vs Q1 2018
# Fuente: INE, Índice de Precios de Vivienda
IPV_FACTORS = {
    "Valencia":  1.52,  # +52% desde 2018
}   

def explain_prediction(
    listing: dict,
    city: str,
    announced_price: Optional[int] = None,
    artifacts: Optional[ModelArtifacts] = None,
) -> dict:
    """
    Función principal — predice el precio justo por m² y genera la explicación SHAP.

    Args:
        listing:          dict con los campos de PropertyListing
        city:             "Madrid" | "Barcelona" | "Valencia"
        announced_price:  precio anunciado en € (para calcular desviación)
        artifacts:        artefactos del modelo (singleton si no se pasa)

    Returns:
        dict con:
        - predicted_price_sqm:  precio justo estimado en €/m²
        - predicted_price_total: precio justo total en €
        - announced_price:      precio anunciado en €
        - deviation_pct:        % desviación (positivo = sobrevalorado)
        - verdict:              "ganga" | "precio_justo" | "sobrevalorado"
        - shap_contributions:   lista de contribuciones por feature
        - top_factors:          top 5 factores más influyentes (para el LLM)
        - base_price_sqm:       precio base del modelo (valor esperado)
    """
    if city not in SUPPORTED_CITIES:
        raise ValueError(f"Ciudad no soportada: {city}. Opciones: {SUPPORTED_CITIES}")

    if artifacts is None:
        artifacts = ModelArtifacts.get()

    # ── Preparar features ─────────────────────────────────────────────────────
    X = prepare_features(listing, city, artifacts)
    sqm_built = listing.get("sqm_built", 1)

    # ── Predicción ────────────────────────────────────────────────────────────
    model     = artifacts.models[city]
    explainer = artifacts.explainers[city]

    ipv = IPV_FACTORS.get(city, 1.40)
    predicted_price_sqm   = float(model.predict(X)[0]) * ipv
    predicted_price_total = round(predicted_price_sqm * sqm_built)

    # ── SHAP values ───────────────────────────────────────────────────────────
    shap_values = explainer.shap_values(X)  # array shape (1, n_features)
    shap_array  = shap_values[0]            # valores para este inmueble
    base_value  = float(explainer.expected_value)  # precio medio del modelo

    feature_names = list(X.columns)

    # ── Construir contribuciones por feature ──────────────────────────────────
    contributions = []
    for i, (feature, shap_val) in enumerate(zip(feature_names, shap_array)):
        feature_val = float(X.iloc[0, i])
        contributions.append({
            "feature":       feature,
            "label":         FEATURE_LABELS.get(feature, feature),
            "shap_value":    round(float(shap_val), 4),
            "feature_value": round(feature_val, 4),
            "direction":     "sube_precio" if shap_val > 0 else "baja_precio",
        })

    # Ordenar por impacto absoluto
    contributions.sort(key=lambda x: abs(x["shap_value"]), reverse=True)

    # Filtrar features de ubicación raw — no son explicables al usuario
    EXCLUDE_FROM_TOP = {"latitude", "longitude"}

    top_factors = []
    for c in contributions:
        if c["feature"] in EXCLUDE_FROM_TOP:
            continue
        impact_sqm   = round(c["shap_value"], 2)
        impact_total = round(c["shap_value"] * sqm_built)
        top_factors.append({
            "factor":       c["label"],
            "impact_sqm":   impact_sqm,
            "impact_total": impact_total,
            "direction":    c["direction"],
        })
        if len(top_factors) == 5:
            break

    """
    # ── Top 5 factores para el LLM ────────────────────────────────────────────
    # El LLM recibe esto para generar la explicación en lenguaje natural
    top_factors = []
    for c in contributions[:5]:
        impact_sqm = round(c["shap_value"], 2)
        impact_total = round(c["shap_value"] * sqm_built)
        top_factors.append({
            "factor":        c["label"],
            "impact_sqm":    impact_sqm,    # €/m² que suma o resta
            "impact_total":  impact_total,  # € totales que suma o resta
            "direction":     c["direction"],
        })
    """
    # ── Desviación respecto al precio anunciado ───────────────────────────────
    deviation_pct = None
    verdict       = None

    if announced_price is not None and sqm_built > 0:
        announced_price_sqm = announced_price / sqm_built
        deviation_pct = round(
            (announced_price_sqm - predicted_price_sqm) / predicted_price_sqm * 100, 2
        )
        if deviation_pct > 10:
            verdict = "sobrevalorado"
        elif deviation_pct < -10:
            verdict = "ganga"
        else:
            verdict = "precio_justo"

    result = {
        "city":                  city,
        "predicted_price_sqm":   round(predicted_price_sqm, 2),
        "predicted_price_total": predicted_price_total,
        "announced_price":       announced_price,
        "announced_price_sqm":   round(announced_price / sqm_built, 2) if announced_price else None,
        "deviation_pct":         deviation_pct,
        "verdict":               verdict,
        "base_price_sqm":        round(base_value, 2),
        "shap_contributions":    contributions,
        "top_factors":           top_factors,
    }

    logger.info(f"[{city}] Predicción: {predicted_price_sqm:,.0f} €/m² "
                f"({predicted_price_total:,} € total)")
    if verdict:
        logger.info(f"[{city}] Veredicto: {verdict} ({deviation_pct:+.1f}%)")

    return result


# ── Gráficas SHAP para la memoria del TFM ────────────────────────────────────

def generate_shap_plots(sample_size: int = 500) -> None:
    """
    Genera gráficas SHAP globales para Valencia.
    - summary_plot: importancia global de features
    - bar_plot:     ranking de importancia media absoluta
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        logger.warning("matplotlib no disponible — saltando gráficas SHAP")
        return

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    artifacts  = ModelArtifacts.get()
    processed_dir = ROOT / "data" / "processed"

    for city in SUPPORTED_CITIES:
        logger.info(f"Generando gráficas SHAP para {city}...")

        # Solo Valencia — carga directa sin filtro por ciudad
        X_city = pd.read_csv(processed_dir / "X_train.csv")

        if len(X_city) > sample_size:
            X_city = X_city.sample(sample_size, random_state=42)

        explainer = artifacts.explainers[city]
        shap_vals = explainer.shap_values(X_city)

        X_plot = X_city.rename(columns=FEATURE_LABELS)
        feature_names_readable = [FEATURE_LABELS.get(c, c) for c in X_city.columns]

        # Summary plot
        plt.figure(figsize=(12, 8))
        shap.summary_plot(
            shap_vals, X_plot,
            feature_names=feature_names_readable,
            show=False, max_display=15,
        )
        plt.title(f"SHAP Summary — {city}", fontsize=14, pad=20)
        plt.tight_layout()
        plt.savefig(REPORTS_DIR / f"shap_summary_{city.lower()}.png", dpi=150, bbox_inches="tight")
        plt.close()

        # Bar plot
        plt.figure(figsize=(10, 7))
        shap.summary_plot(
            shap_vals, X_plot,
            feature_names=feature_names_readable,
            plot_type="bar", show=False, max_display=15,
        )
        plt.title(f"SHAP Feature Importance — {city}", fontsize=14, pad=20)
        plt.tight_layout()
        plt.savefig(REPORTS_DIR / f"shap_importance_{city.lower()}.png", dpi=150, bbox_inches="tight")
        plt.close()

        logger.success(f"Gráficas SHAP guardadas para {city}")

# ── Test rápido ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Inmueble de prueba — piso en Madrid
    test_listing = {
        "sqm_built":        80,
        "rooms":            3,
        "bathrooms":        2,
        "has_elevator":     True,
        "has_ac":           True,
        "has_terrace":      False,
        "has_parking":      False,
        "has_pool":         False,
        "has_doorman":      False,
        "has_garden":       False,
        "has_storage_room": False,
        "has_wardrobe":     True,
        "is_duplex":        False,
        "is_studio":        False,
        "is_top_floor":     False,
        "year_built":       1995,
        "floor":            "3ª",
        "building_floors":  8,
        "building_units":   40,
        "amenity_id":       2,
        "cadastral_quality": 5,
        "orientation_south": True,
        "orientation_north": False,
        "orientation_east":  False,
        "orientation_west":  False,
        "built_type_1":     False,
        "built_type_2":     True,
        "built_type_3":     False,
        "latitude":  40.4530,   # Chamartín
        "longitude": -3.6883,
        "distance_metro":   0.3,
    }

    announced_price = 350_000  # € — precio que pide el vendedor

    result = explain_prediction(
        listing=test_listing,
        city="Madrid",
        announced_price=announced_price,
    )

    print("\n" + "═" * 50)
    print(f"  RESULTADO HOUSEWISE AI")
    print("═" * 50)
    print(f"  Precio justo estimado:  {result['predicted_price_sqm']:,.0f} €/m²")
    print(f"  Precio total estimado:  {result['predicted_price_total']:,} €")
    print(f"  Precio anunciado:       {result['announced_price']:,} €")
    print(f"  Desviación:             {result['deviation_pct']:+.1f}%")
    print(f"  Veredicto:              {result['verdict'].upper()}")
    print("\n  Top factores que explican el precio:")
    for i, f in enumerate(result["top_factors"], 1):
        arrow = "▲" if f["direction"] == "sube_precio" else "▼"
        print(f"  {i}. {arrow} {f['factor']:35s} {f['impact_total']:+,} €")
    print("═" * 50)

    # Generar gráficas para el TFM
    logger.info("Generando gráficas SHAP para el TFM...")
    generate_shap_plots()
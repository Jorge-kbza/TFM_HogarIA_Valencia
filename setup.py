"""
setup.py — Prepara todos los artefactos necesarios para la API de HogarIA.

Ejecuta en orden:
  1. ETL Cleaner      → data/processed/listings_clean.csv
  2. Feature Eng.     → data/processed/X_train.csv + scaler.pkl + zone_clusters.pkl
  3. Training XGBoost → data/models/xgboost_valencia.pkl

Uso:
  python3 setup.py
  python3 setup.py --skip-etl   # salta cleaner y feature_eng, solo reentrena
"""

import sys
import argparse
from pathlib import Path

from models.anomaly_detection import train_isolation_forests

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from loguru import logger

logger.remove()
logger.add(sys.stdout, format="{time:HH:mm:ss} | {level} | {message}", level="INFO")


def check_raw_data():
    """Verifica que los ficheros de datos crudos existen antes de empezar."""
    required = [
        ROOT / "data" / "raw" / "idealista18" / "Valencia_Sale.csv",
        ROOT / "data" / "raw" / "opendata" / "valenbisi.geojson",
        ROOT / "data" / "raw" / "opendata" / "emt.geojson",
        ROOT / "data" / "raw" / "opendata" / "fgv.geojson",
        ROOT / "data" / "raw" / "opendata" / "centros_educativos.geojson",
        ROOT / "data" / "raw" / "opendata" / "zonas_verdes.geojson",
        ROOT / "data" / "raw" / "opendata" / "barrios.geojson",
        ROOT / "data" / "raw" / "opendata" / "protected_trees.geojson",
        ROOT / "data" / "raw" / "opendata" / "vulnerabilidad-por-barrios.csv",
    ]
    missing = [str(p) for p in required if not p.exists()]
    if missing:
        logger.error("Faltan ficheros de datos:")
        for m in missing:
            logger.error(f"  ✗ {m}")
        sys.exit(1)
    logger.success(f"Datos crudos verificados ({len(required)} ficheros)")


def run_cleaner():
    logger.info("═" * 50)
    logger.info("PASO 1/3 — ETL Cleaner + Enricher Open Data")
    logger.info("═" * 50)
    from etl.cleaner import run_cleaner
    df = run_cleaner()
    logger.success(f"Cleaner completado — {len(df):,} inmuebles, {len(df.columns)} columnas")
    return df


def run_feature_engineering():
    logger.info("═" * 50)
    logger.info("PASO 2/3 — Feature Engineering")
    logger.info("═" * 50)
    from etl.feature_engineering import run_feature_engineering
    X_train, X_test, y_train, y_test = run_feature_engineering()
    logger.success(f"Features completadas — {len(X_train.columns)} features, "
                   f"{len(X_train):,} train / {len(X_test):,} test")
    return X_train, X_test, y_train, y_test


def run_training():
    logger.info("═" * 50)
    logger.info("PASO 3/3 — Entrenamiento XGBoost")
    logger.info("═" * 50)
    from models.train_xgboost import run_training
    run_training()


def verify_artifacts():
    """Verifica que todos los artefactos necesarios para la API existen."""
    required = [
        ROOT / "data" / "models" / "xgboost_valencia.pkl",
        ROOT / "data" / "models" / "scaler.pkl",
        ROOT / "data" / "models" / "zone_clusters.pkl",
        ROOT / "data" / "models" / "zone_price.pkl",
        ROOT / "data" / "processed" / "listings_clean.csv",
        ROOT / "data" / "processed" / "X_train.csv",
    ]
    missing = [str(p) for p in required if not p.exists()]
    if missing:
        logger.error("Faltan artefactos tras el setup:")
        for m in missing:
            logger.error(f"  ✗ {m}")
        sys.exit(1)
    logger.success("Todos los artefactos generados correctamente:")
    for p in required:
        size = p.stat().st_size / 1024
        logger.info(f"  ✓ {p.name} ({size:.0f} KB)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Setup HogarIA — genera artefactos del modelo")
    parser.add_argument("--skip-etl", action="store_true",
                        help="Salta cleaner y feature engineering, solo reentrena el modelo")
    args = parser.parse_args()

    logger.info("╔══════════════════════════════════════════╗")
    logger.info("║        HOGARIA — SETUP COMPLETO          ║")
    logger.info("╚══════════════════════════════════════════╝")

    check_raw_data()

    if not args.skip_etl:
        run_cleaner()
        run_feature_engineering()
    else:
        logger.warning("--skip-etl activo: saltando cleaner y feature engineering")

    run_training()
    train_isolation_forests()
    verify_artifacts()

    logger.info("╔══════════════════════════════════════════╗")
    logger.success("║  Setup completado. Puedes levantar la API ║")
    logger.info("╚══════════════════════════════════════════╝")
    logger.info("  docker compose up -d --build")
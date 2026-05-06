"""
train_xgboost.py — Entrenamiento del modelo XGBoost de predicción de precio por m².

Responsabilidades:
- Cargar X_train, X_test, y_train, y_test generados por feature_engineering.py
- Transformar target a precio por m² (más robusto temporalmente que precio absoluto)
- Entrenar XGBoost con búsqueda de hiperparámetros (RandomizedSearchCV)
- Evaluar con métricas estándar: MAE, RMSE, R²
- Generar análisis de importancia de features
- Guardar modelo entrenado para producción

Input:  data/processed/X_train.csv, X_test.csv, y_train.csv, y_test.csv
Output: data/models/xgboost_valencia.pkl
        data/models/feature_importance_valencia.csv
"""

from __future__ import annotations

import sys
import pickle
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from loguru import logger
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import RandomizedSearchCV, KFold
from xgboost import XGBRegressor

warnings.filterwarnings("ignore")

# ── Paths ─────────────────────────────────────────────────────────────────────

ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT / "data" / "processed"
MODELS_DIR    = ROOT / "data" / "models"

# ── Logging ───────────────────────────────────────────────────────────────────

logger.remove()
logger.add(sys.stdout, format="{time:HH:mm:ss} | {level} | {message}", level="DEBUG")
logger.add(ROOT / "logs" / "train_model.log", rotation="10 MB", level="DEBUG")

# ── Configuración ─────────────────────────────────────────────────────────────

RANDOM_STATE = 42
N_ITER_SEARCH = 30   # iteraciones RandomizedSearchCV — sube a 50 si tienes tiempo
CV_FOLDS = 5         # folds de cross-validation

PARAM_GRID = {
    "n_estimators":      [300, 500, 700, 1000],
    "max_depth":         [3, 4, 5, 6],
    "learning_rate":     [0.01, 0.05, 0.1],
    "subsample":         [0.6, 0.7, 0.8],
    "colsample_bytree":  [0.6, 0.7, 0.8],
    "min_child_weight":  [3, 5, 7, 10],
    "reg_alpha":         [0.1, 0.5, 1.0, 2.0],
    "reg_lambda":        [2.0, 3.0, 5.0],
    "gamma":             [0.1, 0.3, 0.5, 1.0],
}


# ── Carga de datos ────────────────────────────────────────────────────────────

def load_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """
    Carga los datasets generados por feature_engineering.py.
    Solo Valencia — no hay filtro por ciudad.
    """
    logger.info("Cargando datasets...")

    X_train = pd.read_csv(PROCESSED_DIR / "X_train.csv")
    X_test  = pd.read_csv(PROCESSED_DIR / "X_test.csv")
    y_train = pd.read_csv(PROCESSED_DIR / "y_train.csv").squeeze()
    y_test  = pd.read_csv(PROCESSED_DIR / "y_test.csv").squeeze()

    logger.info(f"X_train: {X_train.shape} | X_test: {X_test.shape}")

    # ── Transformar target a precio por m² ───────────────────────────────────
    scaler = load_scaler()

    sqm_col_idx = 0
    sqm_mean = scaler.mean_[sqm_col_idx]
    sqm_std  = scaler.scale_[sqm_col_idx]

    sqm_train = X_train["sqm_built"] * sqm_std + sqm_mean
    sqm_test  = X_test["sqm_built"]  * sqm_std + sqm_mean

    y_train_sqm = (y_train / sqm_train).round(2)
    y_test_sqm  = (y_test  / sqm_test).round(2)

    # Filtrar outliers extremos del target
    mask_train = (y_train_sqm >= 500) & (y_train_sqm <= 15_000)
    mask_test  = (y_test_sqm  >= 500) & (y_test_sqm  <= 15_000)

    X_train     = X_train[mask_train].reset_index(drop=True)
    X_test      = X_test[mask_test].reset_index(drop=True)
    y_train_sqm = y_train_sqm[mask_train].reset_index(drop=True)
    y_test_sqm  = y_test_sqm[mask_test].reset_index(drop=True)

    logger.info(f"Target transformado a €/m²")
    logger.info(f"y_train — media: {y_train_sqm.mean():,.0f} €/m² | "
                f"mediana: {y_train_sqm.median():,.0f} €/m² | "
                f"std: {y_train_sqm.std():,.0f} €/m²")
    logger.info(f"Filas train tras filtro outliers: {len(X_train):,}")

    return X_train, X_test, y_train_sqm, y_test_sqm


def load_scaler() -> object:
    """Carga el StandardScaler guardado por feature_engineering.py."""
    scaler_path = MODELS_DIR / "scaler.pkl"
    if not scaler_path.exists():
        raise FileNotFoundError(
            f"No se encontró el scaler en {scaler_path}. "
            "Ejecuta feature_engineering.py primero."
        )
    with open(scaler_path, "rb") as f:
        return pickle.load(f)


# ── Entrenamiento ─────────────────────────────────────────────────────────────

def train_baseline(
    X_train: pd.DataFrame,
    y_train: pd.Series,
) -> XGBRegressor:
    """Entrena un modelo baseline con hiperparámetros por defecto."""
    logger.info("Entrenando modelo baseline (hiperparámetros por defecto)...")

    baseline = XGBRegressor(
        n_estimators=300,
        max_depth=6,
        learning_rate=0.1,
        random_state=RANDOM_STATE,
        n_jobs=-1,
        verbosity=0,
    )
    baseline.fit(X_train, y_train)
    logger.info("Baseline entrenado")
    return baseline


def search_hyperparameters(
    X_train: pd.DataFrame,
    y_train: pd.Series,
) -> XGBRegressor:
    """
    Búsqueda aleatoria de hiperparámetros con cross-validation.
    Métrica de optimización: neg_mean_absolute_error.
    """
    logger.info(f"Búsqueda de hiperparámetros — {N_ITER_SEARCH} iteraciones, "
                f"{CV_FOLDS} folds CV...")
    logger.info("Esto puede tardar varios minutos...")

    base_model = XGBRegressor(
        random_state=RANDOM_STATE,
        n_jobs=-1,
        verbosity=0,
        tree_method="hist",
    )

    cv = KFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)

    search = RandomizedSearchCV(
        estimator=base_model,
        param_distributions=PARAM_GRID,
        n_iter=N_ITER_SEARCH,
        scoring="neg_mean_absolute_error",
        cv=cv,
        random_state=RANDOM_STATE,
        n_jobs=-1,
        verbose=1,
        refit=True,
    )

    search.fit(X_train, y_train)

    logger.info(f"Mejor MAE CV: {-search.best_score_:,.2f} €/m²")
    logger.info(f"Mejores hiperparámetros: {search.best_params_}")

    return search.best_estimator_


# ── Evaluación ────────────────────────────────────────────────────────────────

def evaluate_model(
    model: XGBRegressor,
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_train: pd.Series,
    y_test: pd.Series,
    label: str = "Modelo",
) -> dict:
    """Evalúa el modelo con MAE, RMSE, R² y MAPE."""
    y_pred_train = model.predict(X_train)
    y_pred_test  = model.predict(X_test)

    def compute_metrics(y_true, y_pred, split):
        mae  = mean_absolute_error(y_true, y_pred)
        rmse = np.sqrt(mean_squared_error(y_true, y_pred))
        r2   = r2_score(y_true, y_pred)
        mape = np.mean(np.abs((y_true - y_pred) / y_true)) * 100

        logger.info(f"[{label}] {split}:")
        logger.info(f"  MAE:  {mae:,.2f} €/m²")
        logger.info(f"  RMSE: {rmse:,.2f} €/m²")
        logger.info(f"  R²:   {r2:.4f}")
        logger.info(f"  MAPE: {mape:.2f}%")

        return {"mae": mae, "rmse": rmse, "r2": r2, "mape": mape}

    logger.info("══════════════════════════════════════════")
    logger.info(f"  EVALUACIÓN — {label}")
    logger.info("══════════════════════════════════════════")

    metrics_train = compute_metrics(y_train, y_pred_train, "TRAIN")
    metrics_test  = compute_metrics(y_test,  y_pred_test,  "TEST")

    overfit_ratio = metrics_train["mae"] / metrics_test["mae"]
    if overfit_ratio < 0.7:
        logger.warning(
            f"Posible overfitting — MAE train/test ratio: {overfit_ratio:.2f}. "
            "Considera aumentar regularización (reg_alpha, reg_lambda, max_depth)."
        )

    return {"train": metrics_train, "test": metrics_test}


def analyze_feature_importance(
    model: XGBRegressor,
    feature_names: list[str],
) -> pd.DataFrame:
    """Analiza y guarda la importancia de features del modelo."""
    importance = pd.DataFrame({
        "feature":    feature_names,
        "importance": model.feature_importances_,
    }).sort_values("importance", ascending=False).reset_index(drop=True)

    importance["importance_pct"] = (
        importance["importance"] / importance["importance"].sum() * 100
    ).round(2)

    logger.info("Top 10 features más importantes:")
    for _, row in importance.head(10).iterrows():
        logger.info(f"  {row['feature']:30s} {row['importance_pct']:5.2f}%")

    return importance


# ── Pipeline principal ────────────────────────────────────────────────────────

def run_training() -> XGBRegressor:
    """
    Pipeline completo de entrenamiento para Valencia:
    1. Carga datos y filtra Valencia
    2. Entrena baseline y modelo con búsqueda de hiperparámetros
    3. Evalúa con MAE, RMSE, R², MAPE
    4. Guarda modelo y feature importance en data/models/
    """
    logger.info("══════════════════════════════════════════")
    logger.info("  INICIO ENTRENAMIENTO — XGBoost Valencia")
    logger.info("══════════════════════════════════════════")

    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    # ── Carga ─────────────────────────────────────────────────────────────────
    X_train, X_test, y_train, y_test = load_data()

    # ── Baseline ──────────────────────────────────────────────────────────────
    baseline = train_baseline(X_train, y_train)
    evaluate_model(baseline, X_train, X_test, y_train, y_test, label="Baseline Valencia")

    # ── Búsqueda de hiperparámetros ───────────────────────────────────────────
    best_model = search_hyperparameters(X_train, y_train)
    metrics = evaluate_model(best_model, X_train, X_test, y_train, y_test, label="Mejor Valencia")

    # ── Feature importance ────────────────────────────────────────────────────
    importance = analyze_feature_importance(best_model, list(X_train.columns))
    importance.to_csv(MODELS_DIR / "feature_importance_valencia.csv", index=False)

    # ── Guardar modelo ────────────────────────────────────────────────────────
    model_path = MODELS_DIR / "xgboost_valencia.pkl"
    with open(model_path, "wb") as f:
        pickle.dump(best_model, f)

    logger.success(f"Modelo guardado — MAE: {metrics['test']['mae']:,.2f} €/m² | "
                   f"R²: {metrics['test']['r2']:.4f} | MAPE: {metrics['test']['mape']:.2f}%")

    return best_model


if __name__ == "__main__":
    run_training()
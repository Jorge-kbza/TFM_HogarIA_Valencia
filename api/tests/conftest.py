import sys
from pathlib import Path
import pytest
import numpy as np
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

# Columnas numéricas que usa el scaler — deben coincidir con las que genera prepare_features
NUM_COLS = [
    "sqm_built", "rooms", "bathrooms", "floor_num", "property_age",
    "building_floors", "building_units", "bath_room_ratio", "building_density",
    "extras_score", "amenity_id", "cadastral_quality", "distance_city_center",
    "orientation_score", "sqm_x_quality", "zone_price_index",
    "dist_transporte_min_m", "n_transporte_500m", "n_metro_500m",
    "n_bus_500m", "n_bici_500m", "transport_score",
    "dist_colegio_min_m", "n_colegios_1km", "n_colegios_publicos_1km",
    "n_colegios_concert_1km", "dist_zona_verde_min_m", "m2_zona_verde_500m",
    "n_zonas_verdes_500m", "n_arboles_protegidos_500m", "n_arboles_monumentales_500m",
    "dist_arbol_protegido_min_m", "vul_ind_global", "vul_ind_economico",
    "vul_ind_demografico", "vul_ind_equipamiento",
]

@pytest.fixture(autouse=True)
def mock_model_artifacts():
    mock = MagicMock()
    mock.scaler.feature_names_in_ = NUM_COLS
    mock.scaler.transform.return_value = np.zeros((1, len(NUM_COLS)))
    mock.models = {"Valencia": MagicMock()}
    mock.models["valencia"].predict.return_value = np.array([2500.0])

    mock_iso = MagicMock()
    mock_iso.predict.return_value = np.array([1])
    mock_iso.decision_function.return_value = np.array([0.15])
    mock_iso_features = [
        "sqm_built", "rooms", "bathrooms", "floor_num",
        "property_age", "building_floors", "building_units",
        "bath_room_ratio", "building_density", "extras_score",
        "amenity_id", "cadastral_quality", "distance_city_center",
        "distance_metro", "orientation_score",
    ]

    with patch("api.dependencies.ModelArtifacts") as mock_class, \
         patch("models.anomaly_detection.load_isolation_forest", return_value=(mock_iso, mock_iso_features)):
        mock_class.get.return_value = mock
        yield mock
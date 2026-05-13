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
    "extras_score", "amenity_id", "cadastral_quality", "distance_metro",
    "distance_city_center", "zone_price_index", "sqm_x_quality", "orientation_score",
]

@pytest.fixture(autouse=True)
def mock_model_artifacts():
    mock = MagicMock()
    mock.scaler.feature_names_in_ = NUM_COLS
    mock.scaler.transform.return_value = np.zeros((1, len(NUM_COLS)))
    mock.models = {"valencia": MagicMock()}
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
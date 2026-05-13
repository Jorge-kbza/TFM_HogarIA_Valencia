import sys
from pathlib import Path
import pytest
import numpy as np
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

@pytest.fixture(autouse=True)
def mock_model_artifacts():
    """Evita cargar modelos reales en tests."""

    # Mock para ModelArtifacts (valuation)
    mock = MagicMock()
    # scaler.transform debe devolver un numpy array real
    mock.scaler.transform.return_value = np.zeros((1, 10))
    # el modelo debe devolver un array real
    mock.models = {"valencia": MagicMock()}
    mock.models["valencia"].predict.return_value = np.array([2500.0])

    # Mock para load_isolation_forest (anomaly)
    mock_iso = MagicMock()
    mock_iso_features = ["sqm_built", "rooms", "bathrooms", "floor"]
    mock_iso.decision_function.return_value = np.array([0.1])
    mock_iso.predict.return_value = np.array([1])

    with patch("api.dependencies.ModelArtifacts") as mock_class, \
         patch("models.anomaly_detection.load_isolation_forest", return_value=(mock_iso, mock_iso_features)):
        mock_class.get.return_value = mock
        yield mock
import sys
from pathlib import Path
import pytest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

@pytest.fixture(autouse=True)
def mock_model_artifacts():
    """Evita cargar modelos reales en tests."""
    mock = MagicMock()
    mock.predict.return_value = {"price": 200000, "confidence": 0.85}
    with patch("api.dependencies.ModelArtifacts") as mock_class:
        mock_class.get.return_value = mock
        yield mock
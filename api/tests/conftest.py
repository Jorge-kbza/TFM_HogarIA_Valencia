import sys
from pathlib import Path

# Añade api/ al path para que encuentre main.py
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Añade TFM/ al path para que encuentre models/, etl/, etc.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
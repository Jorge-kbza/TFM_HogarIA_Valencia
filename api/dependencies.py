# 1. Importaciones
from models.explainability import ModelArtifacts

# 2. Función de dependencia
def get_artifacts() -> ModelArtifacts:
    # Devuelve el singleton — ya está cargado desde el lifespan
    return ModelArtifacts.get()
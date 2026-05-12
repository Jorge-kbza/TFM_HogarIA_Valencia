FROM python:3.10-slim

WORKDIR /app

# Dependencias del sistema para shapely
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgeos-dev gcc \
    && rm -rf /var/lib/apt/lists/*

# Requirements sin selenium ni chrome
COPY requirements_api.txt .
RUN pip install --no-cache-dir -r requirements_api.txt

# Código fuente
COPY api/       ./api/
COPY etl/       ./etl/
COPY models/    ./models/
COPY data/models/    ./data/models/
COPY data/raw/opendata/ ./data/raw/opendata/

ENV PYTHONPATH=/app

EXPOSE 8000

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
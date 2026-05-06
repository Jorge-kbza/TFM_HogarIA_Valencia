# Imagen base — Python 3.12 slim para que sea ligera
FROM python:3.12-slim

# Directorio de trabajo dentro del contenedor
WORKDIR /app

# Copiar requirements primero — aprovecha la caché de Docker
# Si no cambian las dependencias no reinstala todo
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copiar el código de la API
COPY . .

# Puerto que expone la API
EXPOSE 8000

# Comando de arranque — sin reload en producción
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
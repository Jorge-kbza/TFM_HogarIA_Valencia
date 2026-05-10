#!/bin/bash
set -e

# Arrancar pantalla virtual
Xvfb :99 -screen 0 1440x900x24 -ac &
XVFB_PID=$!
export DISPLAY=:99

# Esperar a que Xvfb esté listo
sleep 1

echo "🖥️  Xvfb arrancado (PID $XVFB_PID)"

# Ejecutar el scraper pasando todos los argumentos
python idealista_scraper_anuncio.py "$@"

# Limpiar
kill $XVFB_PID 2>/dev/null || true
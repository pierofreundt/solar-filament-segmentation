#!/usr/bin/env sh
# Inicia Filum en local, sin Docker: API e interfaz en http://127.0.0.1:8000
# Uso, desde la raíz del repositorio:  sh scripts/iniciar_plataforma.sh [puerto]
set -e
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
PUERTO="${1:-8000}"

PYTHON="python3"
if [ -x "$RAIZ/.venv/bin/python" ]; then PYTHON="$RAIZ/.venv/bin/python"; fi

# src contiene el paquete filamentos; plataforma/backend contiene la aplicación app
export PYTHONPATH="$RAIZ/src:$RAIZ/plataforma/backend"
echo "Filum en http://127.0.0.1:$PUERTO  (documentación de la API en /api/docs)"
exec "$PYTHON" -m uvicorn app.main:app --host 127.0.0.1 --port "$PUERTO"

"""Configuración común de las pruebas: rutas de src/ y del backend, y un almacén temporal."""

import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "plataforma" / "backend"))

# El almacén de la plataforma va a una carpeta temporal: las pruebas no tocan los datos reales
os.environ.setdefault("FILUM_DIR_ALMACEN", tempfile.mkdtemp(prefix="filum_pruebas_"))
os.environ.setdefault("FILUM_HILOS", "2")

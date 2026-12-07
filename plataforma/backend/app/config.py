"""Configuración central. Todo se lee de variables de entorno con valores por defecto.

Las rutas por defecto son relativas a la raíz del repositorio, así la
plataforma funciona en cualquier computadora sin editar código. En Docker se
cambian con las variables del archivo .env (ver .env.example).
"""

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

RAIZ_REPO = Path(__file__).resolve().parents[3]


def _ruta(variable, defecto):
    valor = os.environ.get(variable)
    if valor:
        return Path(valor)
    return defecto


def _bool(variable, defecto):
    valor = os.environ.get(variable)
    if valor is None:
        return defecto
    return valor.strip().lower() in ("1", "true", "si", "sí", "yes")


# Dónde están los datos de MAGFiLO (solo lectura)
DIR_DATOS = _ruta("FILUM_DIR_DATOS", RAIZ_REPO / "datos" / "MAGFiLO_1.0_Kaggle_2026")
# Pesos y ficha del modelo
DIR_MODELOS = _ruta("FILUM_DIR_MODELOS", RAIZ_REPO / "modelos")
# Métricas de evaluación del modelo (las escribe el notebook 02)
DIR_RESULTADOS = _ruta("FILUM_DIR_RESULTADOS", RAIZ_REPO / "resultados" / "etapa_2_unet")
# Base de datos, imágenes de cada análisis, caché de GONG y logs (lectura y escritura)
DIR_ALMACEN = _ruta("FILUM_DIR_ALMACEN", RAIZ_REPO / "plataforma" / "almacen")
# Interfaz web; si existe, el backend también la sirve (uso local sin Docker)
DIR_FRONTEND = _ruta("FILUM_DIR_FRONTEND", RAIZ_REPO / "plataforma" / "frontend")

# Archivo público de imágenes H-alfa de la red GONG (National Solar Observatory).
# Es la misma dirección que aparece en el campo "url" de las anotaciones de MAGFiLO.
GONG_URL_BASE = os.environ.get("FILUM_GONG_URL", "https://gong2.nso.edu/HA/hag/")
GONG_HABILITADO = _bool("FILUM_GONG_HABILITADO", True)
GONG_TIEMPO_ESPERA = float(os.environ.get("FILUM_GONG_TIEMPO_ESPERA", "20"))

# Validación de imágenes subidas
MAX_MB_SUBIDA = float(os.environ.get("FILUM_MAX_MB_SUBIDA", "15"))
LADO_MINIMO = int(os.environ.get("FILUM_LADO_MINIMO", "512"))
LADO_MAXIMO = int(os.environ.get("FILUM_LADO_MAXIMO", "4096"))

# Hilos de CPU para PyTorch durante la inferencia
HILOS_TORCH = int(os.environ.get("FILUM_HILOS", "4"))

NIVEL_LOG = os.environ.get("FILUM_NIVEL_LOG", "INFO")


def preparar_carpetas():
    for sub in ("analisis", "subidas", "cache_gong", "logs"):
        (DIR_ALMACEN / sub).mkdir(parents=True, exist_ok=True)


def configurar_logs():
    """Logs en consola y en almacen/logs/plataforma.log (rotan a los 2 MB, se guardan 3)."""
    preparar_carpetas()
    formato = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    raiz = logging.getLogger("filum")
    raiz.setLevel(NIVEL_LOG)
    if not raiz.handlers:
        consola = logging.StreamHandler()
        consola.setFormatter(formato)
        raiz.addHandler(consola)
        archivo = RotatingFileHandler(DIR_ALMACEN / "logs" / "plataforma.log",
                                      maxBytes=2_000_000, backupCount=3, encoding="utf-8")
        archivo.setFormatter(formato)
        raiz.addHandler(archivo)
    return raiz

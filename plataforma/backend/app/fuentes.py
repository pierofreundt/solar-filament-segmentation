"""Catálogo de imágenes: de dónde puede venir una imagen para analizar.

Fuentes disponibles:

referencia     100 imágenes de MAGFiLO con anotación que no se usaron para
               entrenar ni para elegir parámetros (partición de prueba del
               proyecto). Solo con estas se pueden calcular Dice, IoU,
               precision, recall o PQ, porque existe una máscara de referencia.
demostracion   180 imágenes de la partición de prueba de Kaggle, sin anotación.
               Funcionan sin conexión a internet.
gong           archivo público de la red GONG (NSO): imágenes H-alfa de disco
               completo, de 2048 x 2048, una por minuto por estación. Es la
               fuente original de MAGFiLO (campo "url" de sus anotaciones).
subida         imágenes cargadas por el usuario desde su computadora.
"""

import json
import logging
import re
import threading
import time
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

from filamentos.datos import (cargar_anotaciones, decodificar_gris, etiquetas_reales,
                              fecha_observacion, leer_gris, particion, sitio_gong)

from . import config

log = logging.getLogger("filum.fuentes")

PATRON_GONG = re.compile(r'href="(\d{14}[BCLMTU]h\.jpg)"')
PATRON_NOMBRE_SEGURO = re.compile(r"^[A-Za-z0-9_.\-]{1,120}$")

DESCRIPCION = {
    "referencia": {
        "titulo": "Prueba con anotación",
        "detalle": "100 imágenes de MAGFiLO no usadas en el entrenamiento. Permiten comparar con la máscara de referencia.",
        "procedencia": "MAGFiLO 1.0 (Ahmadzadeh et al., 2024), imágenes GONG de 2011 a 2015",
        "con_referencia": True,
    },
    "demostracion": {
        "titulo": "Demostración sin conexión",
        "detalle": "180 imágenes de la partición de prueba de Kaggle, sin anotación.",
        "procedencia": "MAGFiLO 1.0, partición de prueba de la competencia de Kaggle",
        "con_referencia": False,
    },
    "gong": {
        "titulo": "GONG en línea",
        "detalle": "Archivo público H-alfa de la red GONG, actualizado cada minuto.",
        "procedencia": "National Solar Observatory, red GONG (gong2.nso.edu/HA/hag)",
        "con_referencia": False,
    },
    "subida": {
        "titulo": "Imágenes cargadas",
        "detalle": "Imágenes H-alfa de disco completo cargadas desde la computadora (JPEG o PNG).",
        "procedencia": "Usuario",
        "con_referencia": False,
    },
}


class Catalogo:
    def __init__(self):
        self._anotaciones = None
        self._prueba = None
        self._demo = None
        self._listados_gong = {}
        self._candado = threading.Lock()

    # Utilidades --------------------------------------------------------------

    def _cargar_anotaciones(self):
        """Lee el JSON de MAGFiLO solo la primera vez que se necesita (48 MB)."""
        with self._candado:
            if self._anotaciones is None:
                ruta = config.DIR_DATOS / "train" / "MAGFiLO_1.0_Annotations_kaggle2026_train.json"
                fotos, info_por_foto, anots_por_id = cargar_anotaciones(ruta)
                prueba = particion(fotos)["prueba"]
                # Se guarda solo lo necesario de las 100 imágenes de prueba
                info = {f: info_por_foto[f] for f in prueba}
                anots = {str(info[f]["id"]): anots_por_id[str(info[f]["id"])] for f in prueba}
                self._anotaciones = (info, anots)
                self._prueba = sorted(prueba)
        return self._anotaciones

    def disponible(self, fuente):
        if fuente == "referencia":
            return (config.DIR_DATOS / "train" / "train_images").exists()
        if fuente == "demostracion":
            return (config.DIR_DATOS / "test" / "test_images").exists()
        if fuente == "gong":
            return config.GONG_HABILITADO
        return fuente == "subida"

    def resumen_fuentes(self):
        filas = []
        for clave, desc in DESCRIPCION.items():
            fila = {"id": clave, "disponible": self.disponible(clave)}
            fila.update(desc)
            filas.append(fila)
        return filas

    @staticmethod
    def _validar_nombre(nombre):
        if not PATRON_NOMBRE_SEGURO.match(nombre or "") or ".." in nombre:
            raise ValueError("Nombre de imagen no válido")

    # Listados ----------------------------------------------------------------

    def listar(self, fuente, fecha=None):
        if fuente == "referencia":
            self._cargar_anotaciones()
            nombres = self._prueba
        elif fuente == "demostracion":
            if self._demo is None:
                carpeta = config.DIR_DATOS / "test" / "test_images"
                self._demo = sorted(p.name for p in carpeta.glob("*.jp*g"))
            nombres = self._demo
        elif fuente == "gong":
            return self.listar_gong(fecha)
        elif fuente == "subida":
            return self.listar_subidas()
        else:
            raise ValueError("Fuente desconocida")
        return [{"nombre": n, "fecha_obs": fecha_observacion(n), "sitio": sitio_gong(n)} for n in nombres]

    def listar_gong(self, fecha=None):
        """Imágenes H-alfa de un día (UTC) en el archivo de GONG, de la más reciente a la más antigua."""
        if not config.GONG_HABILITADO:
            raise ConnectionError("La consulta a GONG está deshabilitada en la configuración")
        if fecha is None:
            dia = datetime.now(timezone.utc).strftime("%Y%m%d")
        else:
            dia = datetime.strptime(fecha, "%Y-%m-%d").strftime("%Y%m%d")
        # Los listados se guardan 5 minutos para no repetir la consulta en cada clic
        guardado = self._listados_gong.get(dia)
        if guardado and time.time() - guardado[0] < 300:
            return guardado[1]
        url = f"{config.GONG_URL_BASE}{dia[:6]}/{dia}/"
        try:
            html = self._descargar(url).decode("utf-8", errors="replace")
        except Exception as exc:
            log.warning("No se pudo consultar %s: %s", url, exc)
            raise ConnectionError("No fue posible conectarse con el archivo de GONG") from exc
        nombres = sorted(set(PATRON_GONG.findall(html)), reverse=True)
        filas = []
        for n in nombres:
            filas.append({"nombre": n, "fecha_obs": fecha_observacion(n), "sitio": sitio_gong(n),
                          "url": f"{config.GONG_URL_BASE}{dia[:6]}/{dia}/{n}"})
        self._listados_gong[dia] = (time.time(), filas)
        return filas

    def listar_subidas(self):
        filas = []
        carpeta = config.DIR_ALMACEN / "subidas"
        for meta in sorted(carpeta.glob("*.json"), reverse=True):
            datos = json.loads(meta.read_text(encoding="utf-8"))
            filas.append(datos)
        return filas

    # Lectura de una imagen ------------------------------------------------------

    def leer(self, fuente, nombre):
        """Devuelve (imagen en gris, metadatos)."""
        self._validar_nombre(nombre)
        meta = {"fuente": fuente, "nombre": nombre, "fecha_obs": fecha_observacion(nombre),
                "sitio": sitio_gong(nombre), "procedencia": DESCRIPCION.get(fuente, {}).get("procedencia")}
        if fuente == "referencia":
            info, _ = self._cargar_anotaciones()
            if nombre not in info:
                raise FileNotFoundError("La imagen no pertenece al conjunto de prueba")
            gris = leer_gris(config.DIR_DATOS / "train" / "train_images" / nombre)
        elif fuente == "demostracion":
            ruta = config.DIR_DATOS / "test" / "test_images" / nombre
            if not ruta.exists():
                raise FileNotFoundError("Imagen no encontrada")
            gris = leer_gris(ruta)
        elif fuente == "gong":
            gris = self._leer_gong(nombre)
            meta["url"] = self._url_gong(nombre)
        elif fuente == "subida":
            ruta = config.DIR_ALMACEN / "subidas" / nombre
            if not ruta.exists():
                raise FileNotFoundError("Imagen no encontrada")
            gris = leer_gris(ruta)
            ruta_meta = ruta.with_suffix(".json")
            if ruta_meta.exists():
                datos = json.loads(ruta_meta.read_text(encoding="utf-8"))
                meta["nombre_original"] = datos.get("nombre_original")
                meta["fecha_obs"] = datos.get("fecha_obs")
                meta["sitio"] = datos.get("sitio")
        else:
            raise ValueError("Fuente desconocida")
        return gris, meta

    def referencia(self, nombre):
        """Imagen de etiquetas anotada (2048 x 2048) de una imagen del conjunto de prueba."""
        info, anots = self._cargar_anotaciones()
        if nombre not in info:
            return None
        return etiquetas_reales(info[nombre], anots)

    def _url_gong(self, nombre):
        dia = nombre[:8]
        return f"{config.GONG_URL_BASE}{dia[:6]}/{dia}/{nombre}"

    def _leer_gong(self, nombre):
        if not PATRON_GONG.match(f'href="{nombre}"'):
            raise ValueError("Nombre de archivo GONG no válido")
        ruta = config.DIR_ALMACEN / "cache_gong" / nombre
        if not ruta.exists():
            contenido = self._descargar(self._url_gong(nombre))
            ruta.write_bytes(contenido)
            log.info("Descargada de GONG: %s (%d KB)", nombre, len(contenido) // 1024)
        return leer_gris(ruta)

    @staticmethod
    def _descargar(url):
        solicitud = urllib.request.Request(url, headers={"User-Agent": "filum-plataforma-academica/1.0"})
        with urllib.request.urlopen(solicitud, timeout=config.GONG_TIEMPO_ESPERA) as respuesta:
            return respuesta.read()

    # Subidas -------------------------------------------------------------------

    def guardar_subida(self, contenido, nombre_original):
        """Valida y guarda una imagen subida. Devuelve sus metadatos o lanza ValueError."""
        max_bytes = config.MAX_MB_SUBIDA * 1024 * 1024
        if len(contenido) == 0:
            raise ValueError("El archivo está vacío")
        if len(contenido) > max_bytes:
            raise ValueError(f"El archivo supera el máximo de {config.MAX_MB_SUBIDA:.0f} MB")
        if contenido[:3] == b"\xff\xd8\xff":
            extension = ".jpg"
        elif contenido[:8] == b"\x89PNG\r\n\x1a\n":
            extension = ".png"
        else:
            raise ValueError("Formato no admitido: se aceptan imágenes JPEG o PNG")
        gris = decodificar_gris(contenido)
        if gris is None:
            raise ValueError("No se pudo leer la imagen; el archivo puede estar dañado")
        alto, ancho = gris.shape
        if min(alto, ancho) < config.LADO_MINIMO:
            raise ValueError(f"La imagen mide {ancho} x {alto} px; el mínimo es {config.LADO_MINIMO} px por lado")
        if max(alto, ancho) > config.LADO_MAXIMO:
            raise ValueError(f"La imagen mide {ancho} x {alto} px; el máximo es {config.LADO_MAXIMO} px por lado")
        if not 0.9 <= ancho / alto <= 1.1:
            raise ValueError("Se espera una imagen de disco solar completo, aproximadamente cuadrada")

        identificador = datetime.now().strftime("%Y%m%d%H%M%S") + "_" + uuid.uuid4().hex[:6]
        nombre = identificador + extension
        carpeta = config.DIR_ALMACEN / "subidas"
        (carpeta / nombre).write_bytes(contenido)
        original = Path(nombre_original or "imagen").name[:120]
        meta = {"nombre": nombre, "nombre_original": original,
                "fecha_obs": fecha_observacion(original), "sitio": sitio_gong(original),
                "ancho": ancho, "alto": alto, "subida": datetime.now().isoformat(timespec="seconds")}
        (carpeta / (identificador + ".json")).write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        log.info("Imagen subida: %s (%s, %d x %d)", nombre, original, ancho, alto)
        return meta

    # Miniaturas -----------------------------------------------------------------

    def miniatura(self, fuente, nombre, lado=320):
        """JPEG reducido de una imagen del catálogo, guardado en caché."""
        self._validar_nombre(nombre)
        carpeta = config.DIR_ALMACEN / "miniaturas" / fuente
        carpeta.mkdir(parents=True, exist_ok=True)
        ruta = carpeta / (Path(nombre).stem + f"_{lado}.jpg")
        if not ruta.exists():
            gris, _ = self.leer(fuente, nombre)
            chica = cv2.resize(gris, (lado, lado), interpolation=cv2.INTER_AREA)
            ok, buf = cv2.imencode(".jpg", chica, [cv2.IMWRITE_JPEG_QUALITY, 82])
            ruta.write_bytes(buf.tobytes())
        return ruta.read_bytes()


def gris_a_png(arreglo):
    ok, buf = cv2.imencode(".png", arreglo)
    return buf.tobytes()


def a_uint8(prob):
    return np.clip(prob * 255 + 0.5, 0, 255).astype(np.uint8)


catalogo = Catalogo()

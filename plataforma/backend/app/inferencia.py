"""Servicio de inferencia: carga el modelo una sola vez y analiza imágenes.

Usa el mismo código de src/filamentos que el notebook de evaluación, de modo
que una imagen analizada en la plataforma da el mismo resultado que en el
notebook con los mismos parámetros.
"""

import json
import logging
import threading
import time

import cv2
import numpy as np
import torch

from filamentos.clasico import UMBRAL_REL_ETAPA_1, segmentar_filamentos
from filamentos.modelo import UNet, contar_parametros
from filamentos.postproceso import (calidad_imagen, describir_instancias,
                                    instancias_desde_probabilidad, predecir_probabilidad)

from . import config

log = logging.getLogger("filum.inferencia")

# Todas las imágenes se llevan a 2048 x 2048, la resolución de GONG y de MAGFiLO.
# Así el área mínima y el cierre morfológico (en píxeles) significan lo mismo
# sin importar el tamaño del archivo subido.
LADO_TRABAJO = 2048

# Valores de respaldo, por si el notebook todavía no guardó los elegidos en validación
POSTPROCESO_RESPALDO = {"umbral": 0.5, "k_cierre": 0, "area_min": 0}

RADIO_SOL_KM = 695_700  # radio solar nominal (IAU 2015)


class ServicioInferencia:
    def __init__(self):
        self.modelo = None
        self.ficha = {}
        self.metricas_prueba = {}
        self.error = None
        self._candado = threading.Lock()

    def cargar(self):
        torch.set_num_threads(config.HILOS_TORCH)
        ruta_pesos = config.DIR_MODELOS / "unet_filamentos.pt"
        ruta_ficha = config.DIR_MODELOS / "unet_filamentos.json"
        ruta_metricas = config.DIR_RESULTADOS / "metricas_modelo.json"
        try:
            if ruta_ficha.exists():
                self.ficha = json.loads(ruta_ficha.read_text(encoding="utf-8"))
            if ruta_metricas.exists():
                self.metricas_prueba = json.loads(ruta_metricas.read_text(encoding="utf-8"))
            modelo = UNet(canales_entrada=1, canales_base=int(self.ficha.get("canales_base", 16)))
            estado = torch.load(ruta_pesos, map_location="cpu", weights_only=True)
            modelo.load_state_dict(estado)
            modelo.eval()
            self.modelo = modelo
            self.error = None
            log.info("Modelo cargado desde %s (%d parámetros)", ruta_pesos.name, contar_parametros(modelo))
        except FileNotFoundError:
            self.error = f"No se encontró {ruta_pesos.name} en {config.DIR_MODELOS}"
            log.error(self.error)
        except Exception as exc:  # noqa: BLE001 - se informa el error en /api/salud
            self.error = f"No se pudo cargar el modelo: {exc}"
            log.exception("Error al cargar el modelo")

    @property
    def listo(self):
        return self.modelo is not None

    def parametros_operacion(self):
        """Umbral, cierre y área mínima elegidos en validación (los guarda el notebook 02)."""
        elegidos = dict(POSTPROCESO_RESPALDO)
        elegidos.update(self.ficha.get("postproceso", {}))
        return elegidos

    def analizar(self, gris, metodo="unet", umbral=None, k_cierre=None, area_min=None):
        """Analiza una imagen en escala de grises.

        Devuelve un diccionario con la probabilidad (solo U-Net), la imagen de
        etiquetas, la lista de filamentos, los indicadores de la imagen y los
        parámetros usados.
        """
        alto_original, ancho_original = gris.shape
        if gris.shape != (LADO_TRABAJO, LADO_TRABAJO):
            interp = cv2.INTER_AREA if max(gris.shape) > LADO_TRABAJO else cv2.INTER_LINEAR
            gris = cv2.resize(gris, (LADO_TRABAJO, LADO_TRABAJO), interpolation=interp)

        t0 = time.perf_counter()
        calidad = calidad_imagen(gris)
        prob = None
        if metodo == "clasico":
            parametros = {"umbral_rel": UMBRAL_REL_ETAPA_1}
            lab, _ = segmentar_filamentos(gris, umbral_rel=UMBRAL_REL_ETAPA_1)
            puntuaciones = None
        else:
            if not self.listo:
                raise RuntimeError(self.error or "El modelo no está cargado")
            parametros = self.parametros_operacion()
            if umbral is not None:
                parametros["umbral"] = float(umbral)
            if k_cierre is not None:
                parametros["k_cierre"] = int(k_cierre)
            if area_min is not None:
                parametros["area_min"] = int(area_min)
            # Un análisis a la vez: dos inferencias simultáneas en CPU solo se estorban
            with self._candado:
                prob = predecir_probabilidad(self.modelo, gris)
            lab, puntuaciones = instancias_desde_probabilidad(
                prob, parametros["umbral"], parametros["k_cierre"], parametros["area_min"])
        filamentos = describir_instancias(lab, puntuaciones)
        duracion = time.perf_counter() - t0

        # Escala aproximada en km por píxel a partir del radio del disco detectado
        radio_px = calidad["radio_disco_rel"] * LADO_TRABAJO / 2
        km_por_px = RADIO_SOL_KM / radio_px if radio_px > 100 else None
        for f in filamentos:
            f["largo_mm"] = None if km_por_px is None else round(f["largo_px"] * km_por_px / 1000, 1)

        area_total = int((lab > 0).sum())
        indicadores = {
            "n_filamentos": len(filamentos),
            "area_total_px": area_total,
            "area_pct_disco": 100 * area_total / max(calidad["area_disco_px"], 1),
            "largo_max_mm": max([f["largo_mm"] or 0 for f in filamentos], default=0),
            "puntuacion_media": None if not puntuaciones else float(np.mean(puntuaciones)),
            "km_por_px": km_por_px,
            "duracion_s": round(duracion, 2),
            "tamano_original": [ancho_original, alto_original],
        }
        return {
            "gris": gris,
            "prob": prob,
            "lab": lab,
            "filamentos": filamentos,
            "indicadores": indicadores,
            "calidad": calidad,
            "parametros": parametros,
            "metodo": metodo,
        }


servicio = ServicioInferencia()

"""Pruebas del paso de probabilidad a filamentos y de los indicadores de calidad."""

import cv2
import numpy as np
import torch

from filamentos.datos import fecha_observacion, normalizar_entrada, sitio_gong
from filamentos.modelo import UNet
from filamentos.postproceso import calidad_imagen, describir_instancias, instancias_desde_probabilidad


def test_cierre_une_fragmentos_y_area_minima_filtra_ruido():
    prob = np.zeros((100, 100), np.float32)
    prob[40:44, 10:45] = 0.9   # dos tramos de un mismo filamento separados por 3 px
    prob[40:44, 48:90] = 0.8
    prob[80:82, 80:82] = 0.95  # mancha de 4 px
    lab, _ = instancias_desde_probabilidad(prob, umbral=0.5, k_cierre=0, area_min=0)
    assert lab.max() == 3
    lab, punt = instancias_desde_probabilidad(prob, umbral=0.5, k_cierre=7, area_min=20)
    assert lab.max() == 1
    assert 0.8 <= punt[0] <= 0.9


def test_describir_instancias():
    lab = np.zeros((50, 50), np.int32)
    lab[10:14, 5:45] = 1
    filas = describir_instancias(lab, [0.7])
    assert filas[0]["area_px"] == 160
    assert 38 <= filas[0]["largo_px"] <= 41
    assert filas[0]["puntuacion"] == 0.7


def test_calidad_de_un_disco_sintetico():
    img = np.full((512, 512), 10, np.uint8)
    cv2.circle(img, (256, 256), 230, 130, -1)
    cal = calidad_imagen(img)
    assert 0.85 < cal["radio_disco_rel"] < 0.95
    assert cal["saturados_pct"] == 0


def test_normalizacion_deja_el_disco_cerca_de_cero():
    img = np.full((256, 256), 5, np.uint8)
    cv2.circle(img, (128, 128), 110, 120, -1)
    x = normalizar_entrada(img)
    assert abs(float(x[128, 128])) < 1e-6
    assert x[0, 0] < -0.9


def test_unet_mantiene_el_tamano():
    modelo = UNet(1, 8)
    salida = modelo(torch.zeros(1, 1, 64, 64))
    assert salida.shape == (1, 1, 64, 64)


def test_nombres_gong():
    assert sitio_gong("20140609195854Bh.jpeg") == "Big Bear (EE. UU.)"
    assert fecha_observacion("20140609195854Bh.jpeg") == "2014-06-09 19:58:54"
    assert fecha_observacion("foto_del_sol.png") is None

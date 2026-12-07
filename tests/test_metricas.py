"""Pruebas de las métricas. El primer caso es el ejemplo de la sesión 11 (S11T, bloque C)."""

import numpy as np
import pytest

from filamentos.metricas import (calcular_ap, confusion_pixeles, dice_iou, emparejar, evaluar_imagen,
                                 matriz_iou, metricas_desde_confusion, panoptic_quality, resumen_instancias)


def iou_cajas(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return inter / (area_a + area_b - inter)


def test_ejemplo_de_clase_s11():
    # Cuatro referencias R1 a R4 y tres predicciones P1 a P3, como en la diapositiva 6 de S11
    referencias = [[0, 0, 4, 4], [6, 0, 10, 4], [0, 6, 4, 10], [6, 6, 10, 10]]
    predicciones = [[0.5, 0.5, 4.5, 4.5], [0.2, 0.2, 4.2, 4.2], [6, 0.5, 10, 4.5]]
    puntuaciones = [0.95, 0.80, 0.70]
    iou = np.array([[iou_cajas(p, r) for r in referencias] for p in predicciones])

    tp, fp, fn, ious_tp, marcas = emparejar(iou, puntuaciones, iou_min=0.5)
    assert (tp, fp, fn) == (2, 1, 2)
    r = resumen_instancias(tp, fp, fn, ious_tp)
    assert r["precision"] == pytest.approx(0.667, abs=1e-3)
    assert r["recall"] == pytest.approx(0.500, abs=1e-3)
    assert r["f1"] == pytest.approx(0.571, abs=1e-3)
    # AP@0,5 del ejemplo simulado: 0,417 en la diapositiva 9 de S11
    assert calcular_ap(marcas, total_referencias=4) == pytest.approx(0.417, abs=1e-3)


def test_dice_iou_basico():
    real = np.zeros((10, 10), np.int32)
    pred = np.zeros((10, 10), np.int32)
    real[0:4, 0:5] = 1   # 20 píxeles
    pred[0:4, 0:3] = 1   # 12 píxeles, todos dentro de la referencia
    dice, iou = dice_iou(pred, real)
    assert dice == pytest.approx(2 * 12 / 32)
    assert iou == pytest.approx(12 / 20)


def test_matriz_iou_y_pq_coinciden_con_la_etapa_1():
    rng = np.random.default_rng(0)
    real = np.zeros((60, 60), np.int32)
    real[5:15, 5:30] = 1
    real[30:40, 10:50] = 2
    real[50:55, 50:58] = 3
    pred = np.zeros_like(real)
    pred[6:15, 5:28] = 1      # buen acierto de la referencia 1
    pred[30:40, 10:28] = 2    # fragmento de la referencia 2 (IoU < 0,5)
    pred[30:40, 31:50] = 3    # otro fragmento de la referencia 2
    pred[20:24, 40:44] = 4    # falso positivo
    puntuaciones = list(rng.random(4))
    fila, _, _ = evaluar_imagen(pred, real, puntuaciones)
    pq_etapa1, tp1, fp1, fn1 = panoptic_quality(pred, real)
    assert (fila["tp"], fila["fp"], fila["fn"]) == (tp1, fp1, fn1) == (1, 3, 2)
    assert fila["pq"] == pytest.approx(pq_etapa1)
    assert matriz_iou(pred, real).shape == (4, 3)


def test_accuracy_engana_con_clases_desbalanceadas():
    # 0,4 % de píxeles de filamento, como en MAGFiLO; predecir todo fondo
    real = np.zeros((1000, 1000), np.uint8)
    real[:4, :] = 1
    pred = np.zeros_like(real)
    m = metricas_desde_confusion(*confusion_pixeles(pred, real))
    assert m["accuracy"] == pytest.approx(0.996)
    assert m["recall"] == 0.0
    assert m["dice"] == 0.0


def test_imagen_sin_predicciones():
    real = np.zeros((20, 20), np.int32)
    real[2:8, 2:8] = 1
    pred = np.zeros_like(real)
    fila, marcas, _ = evaluar_imagen(pred, real)
    assert (fila["tp"], fila["fp"], fila["fn"]) == (0, 0, 1)
    assert fila["pq"] == 0.0
    assert marcas == []

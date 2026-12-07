"""De la probabilidad que entrega la U-Net a filamentos individuales.

La red hace segmentación semántica: dice qué píxeles son filamento, pero no
separa un filamento de otro. La competencia y la métrica PQ piden instancias,
así que se agregan tres pasos clásicos. El umbral y el cierre morfológico son
los de S03; las componentes conectadas (OpenCV) no son del material del curso
y se usaron ya en la etapa 1:

1. umbral de probabilidad: píxel filamento si p >= umbral;
2. cierre morfológico: une fragmentos de un mismo filamento separados por
   pocos píxeles (el problema principal del método de la etapa 1);
3. componentes conectadas: cada región es un filamento; se descartan las de
   área menor a area_min, que suelen ser ruido.

El umbral, el tamaño del cierre y el área mínima se eligen en validación.
"""

import cv2
import numpy as np
import torch

from .datos import mascara_disco, normalizar_entrada


def predecir_probabilidad(modelo, gris, lado_red=1024):
    """Probabilidad de filamento por píxel, del mismo tamaño que la imagen original.

    La imagen se reduce a 1024 x 1024 (resolución de entrenamiento), pasa por la
    red y la probabilidad se amplía de vuelta con interpolación bilineal.
    """
    alto, ancho = gris.shape
    reducida = cv2.resize(gris, (lado_red, lado_red), interpolation=cv2.INTER_AREA)
    x = torch.from_numpy(normalizar_entrada(reducida))[None, None]
    modelo.eval()
    with torch.no_grad():
        prob = torch.sigmoid(modelo(x))[0, 0].numpy()
    if (alto, ancho) != (lado_red, lado_red):
        prob = cv2.resize(prob, (ancho, alto), interpolation=cv2.INTER_LINEAR)
    return prob.astype(np.float32)


def instancias_desde_probabilidad(prob, umbral=0.5, k_cierre=0, area_min=0):
    """Convierte la probabilidad en una imagen de etiquetas (0 fondo, 1..N filamentos).

    Devuelve también una puntuación por filamento: la probabilidad media de sus
    píxeles. Sirve para ordenar las detecciones al calcular AP@0,5 (S11), pero no
    es una probabilidad calibrada.
    """
    mascara = (prob >= umbral).astype(np.uint8)
    if k_cierre > 1:
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_cierre, k_cierre))
        mascara = cv2.morphologyEx(mascara, cv2.MORPH_CLOSE, k)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mascara, connectivity=8)
    nuevas = np.zeros(n, np.int32)
    nuevo = 0
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] >= area_min:
            nuevo += 1
            nuevas[i] = nuevo
    lab = nuevas[lab]

    puntuaciones = []
    if nuevo > 0:
        sumas = np.bincount(lab.ravel(), weights=prob.ravel(), minlength=nuevo + 1)
        areas = np.bincount(lab.ravel(), minlength=nuevo + 1)
        for k in range(1, nuevo + 1):
            puntuaciones.append(float(sumas[k] / max(areas[k], 1)))
    return lab, puntuaciones


def describir_instancias(lab, puntuaciones=None):
    """Medidas de cada filamento detectado (en píxeles de la imagen original).

    largo: lado mayor del rectángulo de área mínima que lo contiene, una
    aproximación simple a la longitud del filamento.
    """
    filas = []
    n = int(lab.max())
    for k in range(1, n + 1):
        ys, xs = np.nonzero(lab == k)
        if len(xs) == 0:
            continue
        puntos = np.stack([xs, ys], axis=1).astype(np.float32)
        (cx, cy), (w, h), angulo = cv2.minAreaRect(puntos)
        filas.append({
            "id": k,
            "area_px": int(len(xs)),
            "largo_px": float(max(w, h)),
            "ancho_px": float(min(w, h)),
            "centro_x": float(xs.mean()),
            "centro_y": float(ys.mean()),
            "caja": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
            "puntuacion": None if puntuaciones is None else float(puntuaciones[k - 1]),
        })
    return filas


def calidad_imagen(gris):
    """Indicadores simples de calidad para decidir si conviene confiar en el análisis.

    radio_disco_rel: radio del disco detectado dividido por la mitad del lado.
        En las imágenes GONG el disco ocupa casi todo el cuadro (cerca de 0,9);
        un valor muy bajo indica que no se encontró el disco o que la imagen no
        es un disco solar completo.
    contraste: desviación estándar dentro del disco dividida por su mediana.
        Valores muy altos aparecen con nubes, saturación o bordes extraños.
    """
    disco = mascara_disco(gris)
    area = int(disco.sum())
    lado = min(gris.shape)
    radio = float(np.sqrt(area / np.pi)) if area > 0 else 0.0
    if area > 0:
        valores = gris[disco].astype(np.float32)
        mediana = float(np.median(valores))
        contraste = float(valores.std() / max(mediana, 1.0))
    else:
        mediana = 0.0
        contraste = 0.0
    return {
        "radio_disco_rel": radio / (lado / 2),
        "mediana_disco": mediana,
        "contraste": contraste,
        "area_disco_px": area,
        "saturados_pct": float((gris >= 250).mean() * 100),
    }

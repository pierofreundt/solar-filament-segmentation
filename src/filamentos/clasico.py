"""Método clásico de la etapa 1 (sin aprendizaje).

Copia sin cambios de segmentar_filamentos del notebook 01_baseline_clasico.ipynb.
Se mantiene aquí para comparar los dos métodos sobre las mismas imágenes y para
ofrecerlo como referencia en la plataforma web.
"""

import cv2
import numpy as np

# Umbral elegido en la etapa 1 por PQ en 20 imágenes de ajuste
UMBRAL_REL_ETAPA_1 = 0.92


def segmentar_filamentos(gris, umbral_rel=0.85, tam_fondo=101, k_morf=5, area_min=150, erosion_disco=41):
    # 1. Disco solar
    _, disco = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    disco = cv2.erode(disco, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (erosion_disco, erosion_disco)))

    # 2. Fondo local con mediana a media resolución (ventana impar)
    chico = cv2.resize(gris, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    fondo = cv2.medianBlur(chico, (tam_fondo // 2) | 1)
    fondo = cv2.resize(fondo, (gris.shape[1], gris.shape[0]), interpolation=cv2.INTER_LINEAR)
    relativo = gris.astype(np.float32) / (fondo.astype(np.float32) + 1.0)

    # 3. Umbral relativo dentro del disco
    mascara = ((relativo < umbral_rel) & (disco > 0)).astype(np.uint8) * 255

    # 4. Apertura y cierre
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_morf, k_morf))
    mascara = cv2.morphologyEx(mascara, cv2.MORPH_OPEN, k)
    mascara = cv2.morphologyEx(mascara, cv2.MORPH_CLOSE, k)

    # 5. Componentes conectadas, sin las de área pequeña
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mascara, connectivity=8)
    grandes = np.zeros(n, np.int32)
    nuevo = 0
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] >= area_min:
            nuevo += 1
            grandes[i] = nuevo
    return grandes[lab], relativo

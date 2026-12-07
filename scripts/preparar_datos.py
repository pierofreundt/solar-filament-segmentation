"""Prepara las imágenes de entrenamiento a 1024 x 1024 para entrenar la U-Net.

Lee las 707 imágenes con etiqueta (2048 x 2048), las reduce a 1024 x 1024 y
dibuja la máscara binaria de filamentos a esa misma escala. Guarda todo en
datos_cache/ (carpeta ignorada por git, se regenera en unos 2 minutos).

Por qué 1024: el ancho mediano de un filamento anotado es 11 px a 2048; a
1024 queda en 5 a 6 px y a 512 bajaría a 2 o 3 px, demasiado delgado para que
la red lo distinga del ruido.

Uso, desde la raíz del repositorio:
    python scripts/preparar_datos.py
"""

import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

RAIZ_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ_REPO / "src"))

from filamentos.datos import (DIR_TRAIN, cargar_anotaciones, etiquetas_reales,  # noqa: E402
                              leer_gris, mascara_disco, particion)

LADO = 1024
DIR_CACHE = RAIZ_REPO / "datos_cache"


def main():
    DIR_CACHE.mkdir(exist_ok=True)
    fotos, info_por_foto, anots_por_id = cargar_anotaciones()
    grupos = particion(fotos)

    imagenes = np.zeros((len(fotos), LADO, LADO), np.uint8)
    mascaras = np.zeros((len(fotos), LADO, LADO), np.uint8)
    estadisticas = []

    t0 = time.perf_counter()
    for i, f in enumerate(fotos):
        gris = leer_gris(DIR_TRAIN / f)
        # INTER_AREA promedia los píxeles al reducir y evita el aliasing
        imagenes[i] = cv2.resize(gris, (LADO, LADO), interpolation=cv2.INTER_AREA)
        lab = etiquetas_reales(info_por_foto[f], anots_por_id, escala=LADO / gris.shape[0])
        mascaras[i] = (lab > 0).astype(np.uint8)

        disco = mascara_disco(gris)
        estadisticas.append({
            "foto": f,
            "mediana_disco": float(np.median(gris[disco])),
            "p05_disco": float(np.percentile(gris[disco], 5)),
            "fraccion_filamento": float(mascaras[i].mean()),
            "fraccion_filamento_disco": float(mascaras[i].sum() / max(1, cv2.resize(disco.astype(np.uint8), (LADO, LADO), interpolation=cv2.INTER_NEAREST).sum())),
            "n_filamentos": int(lab.max()),
        })
        if (i + 1) % 100 == 0:
            print(f"{i + 1}/{len(fotos)} imágenes, {time.perf_counter() - t0:.0f} s", flush=True)

    np.save(DIR_CACHE / "imagenes_1024.npy", imagenes)
    np.save(DIR_CACHE / "mascaras_1024.npy", mascaras)
    with open(DIR_CACHE / "indice.json", "w", encoding="utf-8") as fh:
        json.dump({"fotos": fotos, "particion": grupos, "estadisticas": estadisticas}, fh, ensure_ascii=False)

    print(f"Listo en {time.perf_counter() - t0:.0f} s: {len(fotos)} imágenes en {DIR_CACHE.name}/")
    print("Entrenamiento, validación y prueba:",
          len(grupos["entrenamiento"]), len(grupos["validacion"]), len(grupos["prueba"]))


if __name__ == "__main__":
    main()

"""Lectura de imágenes, anotaciones y partición del conjunto MAGFiLO.

Las funciones leer_gris y etiquetas_reales vienen del notebook de la etapa 1
(01_baseline_clasico.ipynb) y se mantienen iguales para que la evaluación de la
etapa 2 use la misma referencia que la etapa 1.
"""

import json
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

# Rutas relativas a la raíz del repositorio (nunca rutas absolutas de una PC)
RAIZ_REPO = Path(__file__).resolve().parents[2]
RAIZ_DATOS = RAIZ_REPO / "datos" / "MAGFiLO_1.0_Kaggle_2026"
DIR_TRAIN = RAIZ_DATOS / "train" / "train_images"
JSON_TRAIN = RAIZ_DATOS / "train" / "MAGFiLO_1.0_Annotations_kaggle2026_train.json"
DIR_TEST = RAIZ_DATOS / "test" / "test_images"

# Semilla de la etapa 1. Con ella se reproduce la misma permutación de imágenes.
SEMILLA_PARTICION = 2026


def leer_gris(ruta):
    """Lee una imagen en escala de grises (uint8).

    Se usa imdecode en lugar de imread porque imread no abre rutas con tildes
    en Windows. IMREAD_GRAYSCALE también convierte a un canal las imágenes de
    GONG que vienen guardadas con tres canales iguales.
    """
    datos = np.fromfile(str(ruta), dtype=np.uint8)
    img = cv2.imdecode(datos, cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise FileNotFoundError(ruta)
    return img


def decodificar_gris(contenido):
    """Igual que leer_gris, pero a partir de los bytes de un archivo (subidas web)."""
    datos = np.frombuffer(contenido, dtype=np.uint8)
    return cv2.imdecode(datos, cv2.IMREAD_GRAYSCALE)


def cargar_anotaciones(ruta_json=JSON_TRAIN):
    """Carga el JSON COCO y deja un solo anotador por imagen.

    Cada entrada de 'images' es un par (anotador, imagen). Igual que en la
    etapa 1, se usa el primer anotador que aparece en el archivo.

    Devuelve:
        fotos: lista ordenada de nombres de archivo (707 en train)
        info_por_foto: nombre de archivo -> entrada de 'images' elegida
        anots_por_id: image_id -> lista de filamentos (anotaciones COCO)
    """
    with open(ruta_json, encoding="utf-8") as fh:
        coco = json.load(fh)

    anots_por_id = defaultdict(list)
    for a in coco["annotations"]:
        anots_por_id[str(a["image_id"])].append(a)

    info_por_foto = {}
    for im in coco["images"]:
        if im["file_name"] not in info_por_foto:
            info_por_foto[im["file_name"]] = im

    fotos = sorted(info_por_foto)
    return fotos, info_por_foto, anots_por_id


def anotadores_por_foto(ruta_json=JSON_TRAIN):
    """Todas las entradas (anotadores) de cada imagen; sirve para medir el acuerdo entre personas."""
    with open(ruta_json, encoding="utf-8") as fh:
        coco = json.load(fh)
    por_foto = defaultdict(list)
    for im in coco["images"]:
        por_foto[im["file_name"]].append(im)
    return por_foto


def etiquetas_reales(info_imagen, anots_por_id, escala=1.0):
    """Imagen de etiquetas: 0 es fondo y cada filamento recibe 1, 2, 3, ...

    Con escala=0.5 los polígonos se dibujan directamente a 1024 x 1024, que es
    la resolución de trabajo de la red. Dibujarlos a menor tamaño evita
    reducir una máscara binaria, que borraría los filamentos más delgados.
    """
    h = int(round(info_imagen["height"] * escala))
    w = int(round(info_imagen["width"] * escala))
    lab = np.zeros((h, w), np.int32)
    anotaciones = anots_por_id[str(info_imagen["id"])]
    for k, a in enumerate(anotaciones, start=1):
        seg = a["segmentation"]
        if isinstance(seg, dict):
            # Formato RLE de COCO. No aparece en este conjunto; pycocotools se importa
            # solo aquí para que la plataforma web no dependa de esa librería.
            from pycocotools import mask as mask_utils
            m = mask_utils.decode(mask_utils.frPyObjects(seg, info_imagen["height"], info_imagen["width"])) > 0
            if escala != 1.0:
                m = cv2.resize(m.astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST) > 0
            lab[m] = k
        else:
            for poli in seg:
                pts = np.array(poli, dtype=np.float64).reshape(-1, 2) * escala
                pts = np.round(pts).astype(np.int32)
                cv2.fillPoly(lab, [pts], k)
    return lab


def particion(fotos, semilla=SEMILLA_PARTICION):
    """Divide las 707 imágenes con etiqueta en entrenamiento, validación y prueba.

    Se reutiliza la permutación de la etapa 1 (semilla 2026):
        orden[0:20]    ajuste del umbral del método clásico (etapa 1)
        orden[20:60]   validación de la etapa 1 (40 imágenes)
    En la etapa 2:
        prueba         orden[20:120], 100 imágenes; incluye las 40 de la etapa 1,
                       así los dos métodos se comparan sobre las mismas imágenes
        validacion     orden[120:190], 70 imágenes para elegir la época y los umbrales
        entrenamiento  el resto, 537 imágenes
    Ninguna imagen de prueba se usa para entrenar ni para elegir parámetros.
    """
    rng = np.random.default_rng(semilla)
    orden = rng.permutation(len(fotos))
    prueba = [fotos[k] for k in orden[20:120]]
    validacion = [fotos[k] for k in orden[120:190]]
    entrenamiento = [fotos[k] for k in orden[:20]] + [fotos[k] for k in orden[190:]]
    validacion_etapa_1 = [fotos[k] for k in orden[20:60]]
    return {
        "entrenamiento": entrenamiento,
        "validacion": validacion,
        "prueba": prueba,
        "validacion_etapa_1": validacion_etapa_1,
    }


def mascara_disco(gris, erosion=0):
    """Disco solar con umbral de Otsu, el mismo criterio de la etapa 1."""
    _, disco = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if erosion > 0:
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (erosion, erosion))
        disco = cv2.erode(disco, k)
    return disco > 0


def normalizar_entrada(gris):
    """Normaliza una imagen para la red: cociente con la mediana del disco, menos 1.

    La exposición cambia de una imagen a otra (transparencia del cielo, nubes,
    hora del día). En entrenamiento, la mediana del disco va de 116 a 129 entre
    los percentiles 10 y 90 en El Teide, aunque la mediana de cada estación es
    parecida (127 a 130). Dividir por la mediana del disco deja el disco en
    valores cercanos a 0, los filamentos en valores negativos y el fondo del
    cielo cerca de -1, sin importar la exposición. Es la misma idea del cociente
    con el fondo local que usó el método clásico de la etapa 1.
    """
    disco = mascara_disco(gris)
    if disco.sum() > 0:
        mediana = float(np.median(gris[disco]))
    else:
        mediana = float(np.median(gris))
    mediana = max(mediana, 1.0)
    return gris.astype(np.float32) / mediana - 1.0


def sitio_gong(nombre_archivo):
    """Observatorio de la red GONG según la letra del nombre (por ejemplo ...Ch.jpeg)."""
    sitios = {
        "B": "Big Bear (EE. UU.)",
        "C": "Cerro Tololo (Chile)",
        "L": "Learmonth (Australia)",
        "M": "Mauna Loa (EE. UU.)",
        "T": "El Teide (España)",
        "U": "Udaipur (India)",
    }
    base = Path(nombre_archivo).stem
    if len(base) >= 16 and base[:14].isdigit():
        return sitios.get(base[14], "Desconocido")
    return "Desconocido"


def fecha_observacion(nombre_archivo):
    """Fecha y hora UTC codificadas en el nombre GONG (AAAAMMDDhhmmss), o None."""
    base = Path(nombre_archivo).stem
    if len(base) >= 14 and base[:14].isdigit():
        t = base[:14]
        return f"{t[0:4]}-{t[4:6]}-{t[6:8]} {t[8:10]}:{t[10:12]}:{t[12:14]}"
    return None

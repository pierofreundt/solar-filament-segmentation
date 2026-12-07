"""Archivos de imagen que se guardan con cada análisis.

original.jpg       imagen de entrada reducida a 1024 px (para la interfaz)
probabilidad.png   probabilidad de la U-Net en 8 bits (0 a 255), 1024 px
mascara.png        máscara binaria final a 2048 px (descargable)
superposicion.png  contornos de los filamentos sobre la imagen, 1024 px
referencia.png     máscara anotada a 1024 px, solo en la fuente de referencia
miniatura.jpg      superposición reducida para el historial

La interfaz vuelve a umbralizar probabilidad.png en el navegador, así el
deslizador del umbral responde al instante sin repetir la inferencia.
"""

import cv2
import numpy as np

LADO_VISTA = 1024

# Colores en BGR (OpenCV): predicción naranja #f47230, referencia azul #257de0
NARANJA = (48, 114, 244)
AZUL = (224, 125, 37)


def _png(arreglo):
    ok, buf = cv2.imencode(".png", arreglo)
    return buf.tobytes()


def _jpg(arreglo, calidad=88):
    ok, buf = cv2.imencode(".jpg", arreglo, [cv2.IMWRITE_JPEG_QUALITY, calidad])
    return buf.tobytes()


def reducir(arreglo, lado=LADO_VISTA, vecino=False):
    interp = cv2.INTER_NEAREST if vecino else cv2.INTER_AREA
    return cv2.resize(arreglo, (lado, lado), interpolation=interp)


def superposicion(gris, lab, lab_ref=None, filamentos=None):
    """Contornos de la predicción (naranja) y de la referencia (azul) sobre la imagen."""
    vista = cv2.cvtColor(reducir(gris), cv2.COLOR_GRAY2BGR)
    escala = LADO_VISTA / gris.shape[0]
    if lab_ref is not None:
        ref = reducir((lab_ref > 0).astype(np.uint8), vecino=True)
        contornos, _ = cv2.findContours(ref, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(vista, contornos, -1, AZUL, 2, cv2.LINE_AA)
    pred = reducir((lab > 0).astype(np.uint8), vecino=True)
    contornos, _ = cv2.findContours(pred, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(vista, contornos, -1, NARANJA, 2, cv2.LINE_AA)
    if filamentos:
        for f in filamentos:
            x = int(f["centro_x"] * escala) + 8
            y = int(f["centro_y"] * escala) - 8
            texto = str(f["id"])
            cv2.putText(vista, texto, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (20, 20, 20), 3, cv2.LINE_AA)
            cv2.putText(vista, texto, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    return vista


def guardar_archivos(carpeta, resultado, lab_ref=None):
    gris = resultado["gris"]
    lab = resultado["lab"]
    (carpeta / "original.jpg").write_bytes(_jpg(reducir(gris)))
    (carpeta / "mascara.png").write_bytes(_png(((lab > 0) * 255).astype(np.uint8)))
    if resultado["prob"] is not None:
        prob8 = np.clip(reducir(resultado["prob"]) * 255 + 0.5, 0, 255).astype(np.uint8)
        (carpeta / "probabilidad.png").write_bytes(_png(prob8))
    else:
        # Método clásico: no hay probabilidad; se guarda la máscara como 0 o 255
        (carpeta / "probabilidad.png").write_bytes(_png(reducir(((lab > 0) * 255).astype(np.uint8), vecino=True)))
    if lab_ref is not None:
        ref = reducir(((lab_ref > 0) * 255).astype(np.uint8), vecino=True)
        (carpeta / "referencia.png").write_bytes(_png(ref))
    vista = superposicion(gris, lab, lab_ref, resultado["filamentos"])
    (carpeta / "superposicion.png").write_bytes(_png(vista))
    (carpeta / "miniatura.jpg").write_bytes(_jpg(cv2.resize(vista, (320, 320), interpolation=cv2.INTER_AREA), 80))

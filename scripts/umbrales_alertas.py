"""Calcula los valores por defecto de dos reglas de alerta de la plataforma Filum.

Usa las 537 imágenes de entrenamiento y las mismas funciones con que la
plataforma mide una imagen analizada (calidad_imagen y describir_instancias),
pero aplicadas a los filamentos anotados:

- área filamentaria alta: percentil 95 del área de filamentos como porcentaje
  del disco solar;
- filamento extenso: percentil 95 del largo de los filamentos, medido como el
  lado mayor del rectángulo de área mínima y convertido a megámetros con el
  radio del disco de cada imagen.

Resultado medido: 1,47 % del disco y 348 px a 2048 px (unos 267 Mm). En
plataforma/backend/app/alertas.py se usan redondeados: 1,5 % y 270 Mm.
Tarda unos 2 minutos.

Uso, desde la raíz del repositorio:
    python scripts/umbrales_alertas.py
"""

import sys
from pathlib import Path

import numpy as np

RAIZ_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ_REPO / "src"))

from filamentos.datos import DIR_TRAIN, cargar_anotaciones, etiquetas_reales, leer_gris, particion  # noqa: E402
from filamentos.postproceso import calidad_imagen, describir_instancias  # noqa: E402

RADIO_SOL_KM = 695_700  # radio solar nominal (IAU 2015), el mismo de la plataforma


def main():
    fotos, info_por_foto, anots_por_id = cargar_anotaciones()
    grupos = particion(fotos)

    porcentajes = []   # área de filamentos en % del disco, una por imagen
    largos_mm = []     # largo de cada filamento anotado, en megámetros
    for nombre in grupos["entrenamiento"]:
        gris = leer_gris(DIR_TRAIN / nombre)
        real = etiquetas_reales(info_por_foto[nombre], anots_por_id)
        calidad = calidad_imagen(gris)
        porcentajes.append(100 * (real > 0).sum() / max(calidad["area_disco_px"], 1))
        # km por píxel: radio solar dividido por el radio del disco en píxeles
        radio_px = calidad["radio_disco_rel"] * gris.shape[0] / 2
        km_por_px = RADIO_SOL_KM / radio_px
        for filamento in describir_instancias(real):
            largos_mm.append(filamento["largo_px"] * km_por_px / 1000)

    print(f"Imágenes de entrenamiento: {len(porcentajes)}, filamentos anotados: {len(largos_mm)}")
    print(f"Área filamentaria, percentil 95: {np.percentile(porcentajes, 95):.2f} % del disco")
    print(f"Largo de los filamentos, percentil 95: {np.percentile(largos_mm, 95):.0f} Mm")


if __name__ == "__main__":
    main()

"""Código compartido del proyecto de segmentación de filamentos solares.

Lo usan los notebooks, los scripts de entrenamiento y la plataforma web, para
que el modelo, el post-proceso y las métricas sean exactamente los mismos en
todas partes.

Módulos:
    datos        lectura de imágenes, anotaciones COCO y partición del conjunto
    clasico      método clásico de la etapa 1 (umbral relativo y morfología)
    modelo       arquitectura U-Net
    postproceso  paso de la probabilidad de la red a filamentos individuales
    metricas     Dice, IoU, emparejamiento, precision, recall, F1, AP@0,5 y PQ
"""

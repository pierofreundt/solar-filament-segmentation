# Métricas de evaluación

Resumen de cómo se evalúan los métodos del proyecto. Las funciones están en [`src/filamentos/metricas.py`](../src/filamentos/metricas.py) y sus pruebas en [`tests/test_metricas.py`](../tests/test_metricas.py). Los resultados se calculan en el notebook [`02_unet_filamentos.ipynb`](../notebooks/02_unet_filamentos.ipynb).

## Referencia

Cada imagen de MAGFiLO tiene entre uno y tres anotadores. Como en la etapa 1, la referencia de cada imagen es el primer anotador que aparece en el archivo de anotaciones. `etiquetas_reales` dibuja sus polígonos a 2048 x 2048, la resolución original, con un número entero distinto para cada filamento. Todas las métricas se calculan a esa resolución.

## Métricas de píxel

Los píxeles de las 100 imágenes de prueba se cuentan en una matriz de confusión con filamento como clase positiva, como en S07:

| | Predicho filamento | Predicho fondo |
|---|---|---|
| **Real filamento** | TP | FN |
| **Real fondo** | FP | TN |

| Métrica | Fórmula |
|---|---|
| Accuracy | (TP + TN) / (TP + FP + FN + TN) |
| Precision | TP / (TP + FP) |
| Recall | TP / (TP + FN) |
| Dice | 2 TP / (2 TP + FP + FN) |
| IoU | TP / (TP + FP + FN) |

Solo el 0,38 % de los píxeles de una imagen pertenece a un filamento. Una predicción vacía tendría una accuracy de 99,6 % (lo comprueba `test_accuracy_engana_con_clases_desbalanceadas`), por lo que la accuracy se informa pero no se usa para comparar métodos.

Dice e IoU se calculan en cada imagen sobre las máscaras binarias, con todos los filamentos juntos, y se promedian entre imágenes, igual que en la etapa 1.

## Métricas de filamento

La competencia evalúa filamentos individuales, no píxeles. Cada filamento predicho se compara con cada filamento anotado mediante la IoU de sus máscaras (`matriz_iou`). El emparejamiento (`emparejar`) sigue el procedimiento de S11:

1. Las predicciones se ordenan de mayor a menor puntuación. La puntuación de un filamento es la probabilidad media que la U-Net asigna a sus píxeles.
2. Cada predicción busca el filamento anotado con el que tiene mayor IoU. Si esa IoU es de al menos 0,5 y ese filamento no fue asignado antes, el par es un TP y el filamento queda ocupado; si no, la predicción es un FP (solapamiento insuficiente o duplicado).
3. Los filamentos anotados que quedan sin pareja son FN.

Con TP, FP y FN sumados en todas las imágenes se calculan precision, recall y F1 de filamentos:

| Métrica | Fórmula |
|---|---|
| Precision | TP / (TP + FP) |
| Recall | TP / (TP + FN) |
| F1 | 2 TP / (2 TP + FP + FN) |

### AP@0,5

Se juntan las predicciones de todas las imágenes, se ordenan por puntuación y se calculan precision y recall acumulados. El AP@0,5 es el área bajo esa curva precision-recall con interpolación en todos los puntos, como en S11. La prueba `test_ejemplo_de_clase_s11` reproduce el ejemplo de la clase: TP 2, FP 1, FN 2, precision 0,667, recall 0,500, F1 0,571 y AP@0,5 de 0,417.

El método clásico no asigna una puntuación a sus filamentos. Sin un orden no hay curva, así que para ese método se informan precision, recall y F1, pero no AP.

### Panoptic Quality (PQ)

Es la métrica de la competencia (Kirillov et al., 2019):

PQ = Σ IoU(TP) / (TP + 0,5 FP + 0,5 FN) = SQ x RQ

- SQ (calidad de segmentación) es la IoU media de los pares TP: mide qué tan bien se dibujan los filamentos encontrados.
- RQ (calidad de reconocimiento) es exactamente el F1 de filamentos: mide cuántos se encuentran y cuántos sobran.

La PQ se calcula en cada imagen y se promedia entre imágenes, la misma convención de la etapa 1. Una imagen sin ningún TP tiene PQ 0.

### Umbral de IoU

La definición original de la PQ considera TP los pares con IoU mayor que 0,5, mientras que S11 usa IoU de al menos 0,5. Las dos reglas solo difieren cuando una IoU vale exactamente 0,5. En las 100 imágenes de prueba ocurrió una vez, con la U-Net sin post-proceso en la imagen 20130423072414Th.jpeg: con la regla original la PQ media de ese método pasa de 0,2132 a 0,2124, y los otros dos métodos no cambian. `metricas_modelo.json` guarda las dos versiones (`pq` y `pq_iou_mayor_05`).

## Acuerdo entre anotadores

En las imágenes de prueba con dos o más anotadores se evalúa al segundo anotador contra el primero con las mismas funciones. El resultado indica cuánto coinciden dos especialistas y sirve como punto de comparación para el modelo.

## Indicadores de la plataforma

La plataforma web informa, en cada análisis, el número de filamentos, el área detectada como porcentaje del disco y el largo de cada filamento en megámetros. Son mediciones de la predicción y no métricas de evaluación: no indican si la predicción es correcta. Las métricas de este documento solo se pueden calcular cuando existe anotación, es decir, en las imágenes de la fuente "Referencia" (las 100 de prueba).

El largo en megámetros usa el radio del disco medido en la imagen y el radio solar nominal de 695 700 km, por lo que es una escala aproximada.

## Referencias

- Kirillov, A., He, K., Girshick, R., Rother, C. y Dollár, P. (2019). Panoptic segmentation. *IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, 9396-9405. https://doi.org/10.1109/CVPR.2019.00963
- Material del curso MCD8012: S07 (matriz de confusión, precision, recall y F1) y S11 (IoU, emparejamiento de detecciones, AP@0,5).

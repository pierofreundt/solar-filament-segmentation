"""Métricas de evaluación.

Dos niveles:

Píxel (segmentación semántica): matriz de confusión de píxeles (S07), accuracy,
precision, recall, Dice e IoU entre la máscara predicha y la de referencia.

Filamento (segmentación de instancias): se emparejan filamentos predichos y
anotados con el criterio de S11 (IoU mínima 0,5, cada referencia se asigna una
sola vez, las predicciones se recorren de mayor a menor puntuación). De ahí
salen TP, FP, FN, precision, recall, F1 y AP@0,5. PQ, la métrica de la
competencia, es el IoU medio de los pares emparejados (SQ) por el F1 (RQ).

dice_iou y panoptic_quality son las funciones de la etapa 1, sin cambios.
"""

import numpy as np


def dividir(a, b):
    if b == 0:
        return 0.0
    return a / b


# Nivel píxel ---------------------------------------------------------------

def dice_iou(lab_pred, lab_real):
    """Dice e IoU de la máscara completa de una imagen (etapa 1)."""
    a, b = lab_pred > 0, lab_real > 0
    inter = np.logical_and(a, b).sum()
    suma, union = a.sum() + b.sum(), np.logical_or(a, b).sum()
    dice = 1.0 if suma == 0 else 2 * inter / suma
    iou = 1.0 if union == 0 else inter / union
    return float(dice), float(iou)


def confusion_pixeles(pred_bin, real_bin):
    """TP, FP, FN y TN contados en píxeles. La clase positiva es filamento."""
    p = pred_bin > 0
    r = real_bin > 0
    tp = int(np.logical_and(p, r).sum())
    fp = int(np.logical_and(p, ~r).sum())
    fn = int(np.logical_and(~p, r).sum())
    tn = int(p.size - tp - fp - fn)
    return tp, fp, fn, tn


def metricas_desde_confusion(tp, fp, fn, tn):
    return {
        "accuracy": dividir(tp + tn, tp + fp + fn + tn),
        "precision": dividir(tp, tp + fp),
        "recall": dividir(tp, tp + fn),
        "especificidad": dividir(tn, tn + fp),
        "dice": dividir(2 * tp, 2 * tp + fp + fn),
        "iou": dividir(tp, tp + fp + fn),
    }


# Nivel filamento -------------------------------------------------------------

def matriz_iou(lab_pred, lab_real):
    """IoU entre cada filamento predicho (filas) y cada filamento anotado (columnas).

    Se cuenta en una sola pasada cuántos píxeles comparte cada par (pred, real)
    con np.bincount, en lugar de comparar máscara por máscara.
    """
    n_pred, n_real = int(lab_pred.max()), int(lab_real.max())
    if n_pred == 0 or n_real == 0:
        return np.zeros((n_pred, n_real))
    codigo = lab_pred.ravel().astype(np.int64) * (n_real + 1) + lab_real.ravel()
    inter = np.bincount(codigo, minlength=(n_pred + 1) * (n_real + 1)).reshape(n_pred + 1, n_real + 1)
    area_pred = inter.sum(axis=1)
    area_real = inter.sum(axis=0)
    union = area_pred[:, None] + area_real[None, :] - inter
    iou = inter / np.maximum(union, 1)
    return iou[1:, 1:]


def emparejar(iou, puntuaciones, iou_min=0.5):
    """Emparejamiento de S11 a partir de una matriz IoU (predicciones x referencias).

    Las predicciones se recorren de mayor a menor puntuación. Cada una toma la
    referencia con mayor IoU; si esa IoU es al menos iou_min y la referencia no
    fue asignada antes, es TP. Si no, es FP (duplicado o solapamiento
    insuficiente). Las referencias que quedan sin pareja son FN.

    Devuelve tp, fp, fn, la lista de IoU de los TP y la lista (puntuación, es_tp)
    que se usa para el AP.
    """
    n_pred, n_real = iou.shape
    orden = np.argsort(-np.asarray(puntuaciones, dtype=float), kind="stable")
    usada = [False] * n_real
    tp = 0
    fp = 0
    ious_tp = []
    marcas = []
    for i in orden:
        mejor_j = -1
        mejor_iou = 0.0
        for j in range(n_real):
            if iou[i, j] > mejor_iou:
                mejor_iou = iou[i, j]
                mejor_j = j
        if mejor_j >= 0 and mejor_iou >= iou_min and not usada[mejor_j]:
            usada[mejor_j] = True
            tp += 1
            ious_tp.append(float(mejor_iou))
            marcas.append((float(puntuaciones[i]), True))
        else:
            fp += 1
            marcas.append((float(puntuaciones[i]), False))
    fn = usada.count(False)
    return tp, fp, fn, ious_tp, marcas


def resumen_instancias(tp, fp, fn, ious_tp):
    """Precision, recall y F1 de S11, más SQ, RQ y PQ (Kirillov et al., 2019).

    RQ = TP / (TP + FP/2 + FN/2) es exactamente el F1 de S11.
    SQ = IoU medio de los pares emparejados (calidad del contorno).
    PQ = SQ x RQ.
    """
    precision = dividir(tp, tp + fp)
    recall = dividir(tp, tp + fn)
    f1 = dividir(2 * tp, 2 * tp + fp + fn)
    sq = float(np.mean(ious_tp)) if len(ious_tp) > 0 else 0.0
    if tp + fp + fn == 0:
        pq = 1.0
    else:
        pq = sq * f1
    return {"tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall,
            "f1": f1, "sq": sq, "rq": f1, "pq": pq}


def evaluar_imagen(lab_pred, lab_real, puntuaciones=None, iou_min=0.5):
    """Todas las métricas de una imagen. Sin puntuaciones, todas valen 1 (orden de etiqueta)."""
    if puntuaciones is None:
        puntuaciones = [1.0] * int(lab_pred.max())
    iou = matriz_iou(lab_pred, lab_real)
    if iou.shape[1] == 0:
        tp, fp, fn, ious_tp, marcas = 0, int(lab_pred.max()), 0, [], [(float(s), False) for s in puntuaciones]
    else:
        tp, fp, fn, ious_tp, marcas = emparejar(iou, puntuaciones, iou_min)
    fila = resumen_instancias(tp, fp, fn, ious_tp)
    fila["dice"], fila["iou"] = dice_iou(lab_pred, lab_real)
    fila["n_real"] = int(lab_real.max())
    fila["n_pred"] = int(lab_pred.max())
    return fila, marcas, ious_tp


def calcular_ap(marcas, total_referencias):
    """AP con interpolación de todos los puntos, como en S11 (AP@0,5 = 0,417 en el ejemplo de clase).

    marcas: lista (puntuación, es_tp) de todas las imágenes juntas.
    """
    marcas = sorted(marcas, key=lambda m: -m[0])
    tp_acum = 0
    fp_acum = 0
    precisiones = []
    recalls = []
    for _, es_tp in marcas:
        if es_tp:
            tp_acum += 1
        else:
            fp_acum += 1
        precisiones.append(tp_acum / (tp_acum + fp_acum))
        recalls.append(dividir(tp_acum, total_referencias))
    # En cada punto se usa la mejor precisión alcanzable con un recall igual o mayor
    for k in range(len(precisiones) - 2, -1, -1):
        precisiones[k] = max(precisiones[k], precisiones[k + 1])
    ap = 0.0
    recall_anterior = 0.0
    for k in range(len(recalls)):
        ap += (recalls[k] - recall_anterior) * precisiones[k]
        recall_anterior = recalls[k]
    return ap


def panoptic_quality(lab_pred, lab_real):
    """PQ de la etapa 1 (emparejamiento con IoU > 0,5, que es único). Se usa para verificar."""
    ng, npred = int(lab_real.max()), int(lab_pred.max())
    if ng == 0 and npred == 0:
        return 1.0, 0, 0, 0
    inter = np.bincount(lab_real.ravel() * (npred + 1) + lab_pred.ravel(),
                        minlength=(ng + 1) * (npred + 1)).reshape(ng + 1, npred + 1)
    area_g, area_p = inter.sum(1), inter.sum(0)
    union = area_g[:, None] + area_p[None, :] - inter
    iou = np.where(union > 0, inter / np.maximum(union, 1), 0)[1:, 1:]
    pares = iou > 0.5
    tp = int(pares.sum())
    fp, fn = npred - tp, ng - tp
    pq = iou[pares].sum() / (tp + 0.5 * fp + 0.5 * fn) if (tp + fp + fn) else 1.0
    return float(pq), tp, fp, fn

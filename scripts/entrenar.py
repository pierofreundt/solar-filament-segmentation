"""Entrena la U-Net de filamentos en CPU y guarda los pesos con menor pérdida de validación.

El bucle sigue la estructura vista en clase (S07 y S09): en cada lote se hace
zero_grad, forward, cálculo de la pérdida, backward y step; al final de cada
época se mide la pérdida en validación y se guardan los pesos de la mejor
época, igual que la función entrenar de S07.

Requiere haber corrido antes scripts/preparar_datos.py.

Uso, desde la raíz del repositorio:
    python scripts/entrenar.py               entrenamiento desde cero
    python scripts/entrenar.py --continuar   retoma desde el último punto guardado

Duración medida en una laptop sin GPU (Intel i7 de 4 núcleos): entre 10 y 13
minutos por época según la carga de la máquina; las 15 épocas tomaron 161 minutos.
"""

import argparse
import csv
import json
import random
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset

RAIZ_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ_REPO / "src"))

from filamentos.datos import mascara_disco  # noqa: E402
from filamentos.modelo import UNet, contar_parametros  # noqa: E402

# Hiperparámetros
SEMILLA = 2026
EPOCAS = 15
LOTE = 4                 # 4 recortes por paso: lo que la CPU procesa en unos 3 s
LADO_RECORTE = 384       # recortes de 384 x 384 tomados de la imagen de 1024 x 1024
PROB_CENTRAR = 0.7       # 70 % de los recortes se centran en un filamento (desbalance de clases)
TASA_APRENDIZAJE = 1e-3  # valor por defecto de Adam, el mismo de S07 y S09
CANALES_BASE = 16
HILOS = 8

DIR_CACHE = RAIZ_REPO / "datos_cache"
DIR_MODELOS = RAIZ_REPO / "modelos"
DIR_RESULTADOS = RAIZ_REPO / "resultados" / "etapa_2_unet"


def fijar_semillas(semilla):
    random.seed(semilla)
    np.random.seed(semilla)
    torch.manual_seed(semilla)


class RecortesFilamentos(Dataset):
    """Recortes aleatorios con aumento de datos, para entrenamiento.

    Cada vez que se pide una muestra se elige un recorte distinto, así que en
    cada época la red ve partes diferentes de las mismas imágenes.
    """

    def __init__(self, imagenes, mascaras, medianas, indices, semilla):
        self.imagenes = imagenes
        self.mascaras = mascaras
        self.medianas = medianas
        self.indices = indices
        self.rng = np.random.default_rng(semilla)

    def __len__(self):
        return len(self.indices)

    def __getitem__(self, i):
        k = self.indices[i]
        img = self.imagenes[k]
        msk = self.mascaras[k]
        lado = img.shape[0]
        r = LADO_RECORTE // 2

        # Centro del recorte: sobre un píxel de filamento o en cualquier punto
        filas, cols = np.nonzero(msk)
        if len(filas) > 0 and self.rng.random() < PROB_CENTRAR:
            j = self.rng.integers(len(filas))
            cy = int(filas[j]) + int(self.rng.integers(-r // 2, r // 2 + 1))
            cx = int(cols[j]) + int(self.rng.integers(-r // 2, r // 2 + 1))
        else:
            cy = int(self.rng.integers(r, lado - r))
            cx = int(self.rng.integers(r, lado - r))
        cy = min(max(cy, r), lado - r)
        cx = min(max(cx, r), lado - r)

        x = img[cy - r:cy + r, cx - r:cx + r].astype(np.float32) / self.medianas[k] - 1.0
        y = msk[cy - r:cy + r, cx - r:cx + r].astype(np.float32)

        # Aumento de datos: giros de 90 grados y espejos. Un filamento girado
        # sigue siendo un filamento, y así la red no depende de la orientación.
        giros = int(self.rng.integers(4))
        x = np.rot90(x, giros)
        y = np.rot90(y, giros)
        if self.rng.random() < 0.5:
            x = np.fliplr(x)
            y = np.fliplr(y)
        # Variación de contraste de +-10 %, por las diferencias de exposición entre imágenes
        x = x * float(self.rng.uniform(0.9, 1.1))

        x = torch.from_numpy(np.ascontiguousarray(x))[None]
        y = torch.from_numpy(np.ascontiguousarray(y))[None]
        return x, y


class ImagenesCompletas(Dataset):
    """Imágenes completas de 1024 x 1024, sin aumento, para validación."""

    def __init__(self, imagenes, mascaras, medianas, indices):
        self.imagenes = imagenes
        self.mascaras = mascaras
        self.medianas = medianas
        self.indices = indices

    def __len__(self):
        return len(self.indices)

    def __getitem__(self, i):
        k = self.indices[i]
        x = self.imagenes[k].astype(np.float32) / self.medianas[k] - 1.0
        y = self.mascaras[k].astype(np.float32)
        return torch.from_numpy(x)[None], torch.from_numpy(y)[None]


class PerdidaBCEDice(nn.Module):
    """Entropía cruzada binaria más pérdida Dice.

    La BCE es la pérdida de clasificación binaria de S10, aplicada a cada
    píxel. Sola tiene un problema aquí: el 99,6 % de los píxeles es fondo,
    y la red puede bajar mucho la BCE prediciendo fondo en todas partes. La
    pérdida Dice (1 menos el Dice entre la probabilidad y la máscara) mide el
    solapamiento con los filamentos, así que no se puede reducir ignorándolos.
    """

    def __init__(self):
        super().__init__()
        self.bce = nn.BCEWithLogitsLoss()  # aplica la sigmoide dentro, de forma estable

    def forward(self, logits, objetivo):
        perdida_bce = self.bce(logits, objetivo)
        prob = torch.sigmoid(logits)
        interseccion = (prob * objetivo).sum()
        suma = prob.sum() + objetivo.sum()
        dice = (2 * interseccion + 1.0) / (suma + 1.0)  # el +1 evita dividir entre 0
        return perdida_bce + (1 - dice)


def ejecutar_epoca(modelo, cargador, criterio, optimizador=None):
    """Una pasada por el cargador. Si hay optimizador, entrena; si no, solo evalúa.

    Misma estructura que run_epoch de S07. Devuelve la pérdida media por
    muestra y, en evaluación, el Dice global con umbral 0,5.
    """
    entrenando = optimizador is not None
    modelo.train(entrenando)
    suma_perdida = 0.0
    muestras = 0
    inter = 0.0
    suma_pred = 0.0
    suma_real = 0.0
    t0 = time.perf_counter()
    for paso, (x, y) in enumerate(cargador, start=1):
        if entrenando:
            optimizador.zero_grad()
        with torch.set_grad_enabled(entrenando):
            logits = modelo(x)
            perdida = criterio(logits, y)
            if entrenando:
                perdida.backward()
                optimizador.step()
        suma_perdida += perdida.item() * x.size(0)
        muestras += x.size(0)
        if not entrenando:
            pred = (torch.sigmoid(logits) >= 0.5).float()
            inter += (pred * y).sum().item()
            suma_pred += pred.sum().item()
            suma_real += y.sum().item()
        if entrenando and paso % 30 == 0:
            print(f"    paso {paso}/{len(cargador)}, pérdida {perdida.item():.4f}, "
                  f"{time.perf_counter() - t0:.0f} s", flush=True)
    dice = 2 * inter / (suma_pred + suma_real) if (suma_pred + suma_real) > 0 else 0.0
    return suma_perdida / muestras, dice


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--continuar", action="store_true", help="retomar desde modelos/ultimo_punto.pt")
    args = parser.parse_args()

    fijar_semillas(SEMILLA)
    torch.set_num_threads(HILOS)
    DIR_MODELOS.mkdir(exist_ok=True)
    DIR_RESULTADOS.mkdir(parents=True, exist_ok=True)

    imagenes = np.load(DIR_CACHE / "imagenes_1024.npy")
    mascaras = np.load(DIR_CACHE / "mascaras_1024.npy")
    with open(DIR_CACHE / "indice.json", encoding="utf-8") as fh:
        indice = json.load(fh)
    fotos = indice["fotos"]
    posicion = {f: k for k, f in enumerate(fotos)}
    idx_train = [posicion[f] for f in indice["particion"]["entrenamiento"]]
    idx_val = [posicion[f] for f in indice["particion"]["validacion"]]

    # Mediana del disco de cada imagen (normalización de normalizar_entrada)
    medianas = np.zeros(len(fotos), np.float32)
    for k in range(len(fotos)):
        medianas[k] = max(1.0, float(np.median(imagenes[k][mascara_disco(imagenes[k])])))

    datos_train = RecortesFilamentos(imagenes, mascaras, medianas, idx_train, SEMILLA)
    datos_val = ImagenesCompletas(imagenes, mascaras, medianas, idx_val)
    cargador_train = DataLoader(datos_train, batch_size=LOTE, shuffle=True, num_workers=0)
    cargador_val = DataLoader(datos_val, batch_size=1, shuffle=False, num_workers=0)

    modelo = UNet(canales_entrada=1, canales_base=CANALES_BASE)
    criterio = PerdidaBCEDice()
    optimizador = torch.optim.Adam(modelo.parameters(), lr=TASA_APRENDIZAJE)
    print(f"U-Net con {contar_parametros(modelo):,} parámetros | "
          f"entrenamiento {len(idx_train)} imágenes, validación {len(idx_val)}", flush=True)

    historial = []
    mejor_val = float("inf")
    epoca_inicial = 1
    ruta_ultimo = DIR_MODELOS / "ultimo_punto.pt"
    if args.continuar and ruta_ultimo.exists():
        punto = torch.load(ruta_ultimo, weights_only=False)
        modelo.load_state_dict(punto["modelo"])
        optimizador.load_state_dict(punto["optimizador"])
        historial = punto["historial"]
        mejor_val = punto["mejor_val"]
        epoca_inicial = punto["epoca"] + 1
        datos_train.rng = np.random.default_rng(SEMILLA + epoca_inicial)
        torch.manual_seed(SEMILLA + epoca_inicial)
        print(f"Se retoma desde la época {epoca_inicial}", flush=True)


    for epoca in range(epoca_inicial, EPOCAS + 1):
        t0 = time.perf_counter()
        perdida_train, _ = ejecutar_epoca(modelo, cargador_train, criterio, optimizador)
        with torch.no_grad():
            perdida_val, dice_val = ejecutar_epoca(modelo, cargador_val, criterio)
        duracion = time.perf_counter() - t0
        historial.append({"epoca": epoca, "perdida_train": perdida_train,
                          "perdida_val": perdida_val, "dice_val": dice_val, "segundos": duracion})
        marca = ""
        if perdida_val < mejor_val:
            mejor_val = perdida_val
            torch.save(modelo.state_dict(), DIR_MODELOS / "unet_filamentos.pt")
            marca = "  (mejor hasta ahora, pesos guardados)"
        print(f"Época {epoca:02d}/{EPOCAS} | pérdida train {perdida_train:.4f} | "
              f"pérdida val {perdida_val:.4f} | Dice val {dice_val:.3f} | {duracion / 60:.1f} min{marca}",
              flush=True)

        with open(DIR_RESULTADOS / "historial_entrenamiento.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(historial[0].keys()))
            w.writeheader()
            w.writerows(historial)
        torch.save({"modelo": modelo.state_dict(), "optimizador": optimizador.state_dict(),
                    "historial": historial, "mejor_val": mejor_val, "epoca": epoca}, ruta_ultimo)

    mejor = min(historial, key=lambda h: h["perdida_val"])
    ficha = {
        "arquitectura": "U-Net",
        "canales_entrada": 1,
        "canales_base": CANALES_BASE,
        "parametros": contar_parametros(modelo),
        "lado_entrada": 1024,
        "normalizacion": "imagen / mediana del disco solar - 1",
        "perdida": "BCE + Dice",
        "optimizador": f"Adam, lr={TASA_APRENDIZAJE}",
        "lote": LOTE,
        "lado_recorte": LADO_RECORTE,
        "epocas": EPOCAS,
        "epoca_elegida": mejor["epoca"],
        "perdida_val_elegida": round(mejor["perdida_val"], 4),
        "dice_val_elegida": round(mejor["dice_val"], 4),
        "semilla": SEMILLA,
        "imagenes_entrenamiento": len(idx_train),
        "imagenes_validacion": len(idx_val),
        "minutos_entrenamiento": round(sum(h["segundos"] for h in historial) / 60, 1),
        "fecha": datetime.now().strftime("%Y-%m-%d"),
    }
    with open(DIR_MODELOS / "unet_filamentos.json", "w", encoding="utf-8") as fh:
        json.dump(ficha, fh, ensure_ascii=False, indent=2)
    print("Entrenamiento terminado. Época elegida:", mejor["epoca"], flush=True)


if __name__ == "__main__":
    main()

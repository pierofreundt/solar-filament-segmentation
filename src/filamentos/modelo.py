"""Arquitectura U-Net para segmentar filamentos (Ronneberger et al., 2015).

La red recibe una imagen H-alfa de un canal y devuelve, para cada píxel, un
valor (logit) que después de la sigmoide se interpreta como la probabilidad de
que el píxel pertenezca a un filamento.

Estructura con canales_base = 16 y entrada de 1024 x 1024:

    codificador   1024 -> 512 -> 256 -> 128 -> 64 píxeles por lado
    canales         16 ->  32 ->  64 -> 128 -> 256
    decodificador vuelve a 1024 y en cada nivel concatena el mapa del
                  codificador del mismo tamaño (conexión de salto)

Las conexiones de salto recuperan el detalle fino que se pierde con el
pooling; esto es importante porque un filamento mide de 3 a 12 píxeles de
ancho a 1024 x 1024.
"""

import torch
from torch import nn


class DobleConv(nn.Module):
    """Dos convoluciones 3x3 con padding 1, cada una seguida de BatchNorm y ReLU.

    padding=1 conserva el tamaño del mapa, así la salida tiene el mismo alto y
    ancho que la entrada. BatchNorm normaliza las activaciones de cada canal en
    el lote, lo que estabiliza el entrenamiento con lotes pequeños de CPU. Por
    eso la convolución no usa sesgo (bias=False): BatchNorm ya agrega uno.
    """

    def __init__(self, canales_entrada, canales_salida):
        super().__init__()
        self.bloque = nn.Sequential(
            nn.Conv2d(canales_entrada, canales_salida, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(canales_salida),
            nn.ReLU(inplace=True),
            nn.Conv2d(canales_salida, canales_salida, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(canales_salida),
            nn.ReLU(inplace=True),
        )

    def forward(self, x):
        return self.bloque(x)


class UNet(nn.Module):
    def __init__(self, canales_entrada=1, canales_base=16):
        super().__init__()
        c = canales_base
        # Codificador: cada nivel duplica los canales y MaxPool2d(2) reduce el tamaño a la mitad
        self.enc1 = DobleConv(canales_entrada, c)
        self.enc2 = DobleConv(c, 2 * c)
        self.enc3 = DobleConv(2 * c, 4 * c)
        self.enc4 = DobleConv(4 * c, 8 * c)
        self.pool = nn.MaxPool2d(2)
        # Cuello: el nivel más profundo, con el mayor campo receptivo
        self.cuello = DobleConv(8 * c, 16 * c)
        # Decodificador: ConvTranspose2d con stride 2 duplica el tamaño
        self.up4 = nn.ConvTranspose2d(16 * c, 8 * c, kernel_size=2, stride=2)
        self.dec4 = DobleConv(16 * c, 8 * c)
        self.up3 = nn.ConvTranspose2d(8 * c, 4 * c, kernel_size=2, stride=2)
        self.dec3 = DobleConv(8 * c, 4 * c)
        self.up2 = nn.ConvTranspose2d(4 * c, 2 * c, kernel_size=2, stride=2)
        self.dec2 = DobleConv(4 * c, 2 * c)
        self.up1 = nn.ConvTranspose2d(2 * c, c, kernel_size=2, stride=2)
        self.dec1 = DobleConv(2 * c, c)
        # Convolución 1x1: un logit por píxel (una sola clase: filamento)
        self.salida = nn.Conv2d(c, 1, kernel_size=1)

    def forward(self, x):
        e1 = self.enc1(x)
        e2 = self.enc2(self.pool(e1))
        e3 = self.enc3(self.pool(e2))
        e4 = self.enc4(self.pool(e3))
        b = self.cuello(self.pool(e4))
        # torch.cat une, en la dimensión de canales, lo que sube del decodificador
        # con el mapa del codificador del mismo tamaño (conexión de salto)
        d4 = self.dec4(torch.cat([self.up4(b), e4], dim=1))
        d3 = self.dec3(torch.cat([self.up3(d4), e3], dim=1))
        d2 = self.dec2(torch.cat([self.up2(d3), e2], dim=1))
        d1 = self.dec1(torch.cat([self.up1(d2), e1], dim=1))
        return self.salida(d1)


def contar_parametros(modelo):
    total = 0
    for p in modelo.parameters():
        total += p.numel()
    return total

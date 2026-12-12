# Segmentación de filamentos solares en imágenes H-alfa

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-2.14-EE4C2C?logo=pytorch&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-4.14-5C3EE8?logo=opencv&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.143-009688?logo=fastapi&logoColor=white)
![Kaggle](https://img.shields.io/badge/Kaggle-Filament%20Segmentation%202026-20BEFF?logo=kaggle&logoColor=white)
![Etapa](https://img.shields.io/badge/Etapa-2%3A%20entrega%20final-23466e)

Proyecto del curso **MCD8012 Visión Computacional** (Universidad de Ingeniería y Tecnología, UTEC), basado en la competencia [Solar Filament Segmentation Challenge 2026](https://www.kaggle.com/competitions/filament-segmentation-2026).

**Integrantes:** Armando Canales, Diego Trujillo, Renato Miranda, Joshi Lopez y Piero Freundt.
**Docente:** Itamar F. Salazar Reque.

![Ejemplos del conjunto de prueba](resultados/etapa_2_unet/ejemplos_prueba.png)
<sub>Tres imágenes de prueba: mejor, mediana y peor según la PQ de la U-Net. Verde: filamentos detectados. Naranja: detecciones falsas. Azul: filamentos anotados que no se detectaron.</sub>

## Contenido

1. [Problema](#problema)
2. [Datos](#datos)
3. [Etapa 1: método clásico](#etapa-1-método-clásico)
4. [Etapa 2: U-Net y post-proceso](#etapa-2-u-net-y-post-proceso)
5. [Resultados](#resultados)
6. [Plataforma Filum](#plataforma-filum)
7. [Estructura del repositorio](#estructura-del-repositorio)
8. [Cómo reproducir](#cómo-reproducir)
9. [Entregas](#entregas)
10. [Referencias](#referencias)

## Problema

Los filamentos solares son nubes densas de plasma suspendidas por el campo magnético sobre la superficie del Sol. Están en el origen de eyecciones de masa coronal y tormentas solares que pueden afectar redes eléctricas, sistemas GPS, satélites y vuelos polares. Su marcado manual es lento y depende del observador.

El objetivo es **segmentar cada filamento por separado** (segmentación de instancias) a partir de una imagen H-alfa del disco solar completo.

| | |
|---|---|
| **Entrada** | Imagen H-alfa en escala de grises, 2048 por 2048 píxeles, de la red GONG |
| **Salida** | Una máscara binaria por filamento; para Kaggle, codificada en RLE (formato COCO) |
| **Métrica principal** | Panoptic Quality (PQ), la de la competencia |
| **Métricas de apoyo** | Precision, recall, F1 y AP@0,5 de filamentos; Dice e IoU de píxeles |

## Datos

El repositorio incluye el conjunto **MAGFiLO 1.0** en su versión para Kaggle (carpeta [`datos/`](datos/)), distribuido bajo licencia [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).

| Elemento | Cantidad |
|---|---|
| Imágenes de entrenamiento | 707 |
| Filamentos anotados | 8 199 (entre 1 y 26 por imagen) |
| Imágenes de test de Kaggle (sin etiquetas) | 180 |

Las 707 imágenes con etiqueta se dividen con una permutación fija (semilla 2026), la misma de la etapa 1:

| Conjunto | Imágenes | Uso |
|---|---|---|
| Entrenamiento | 537 | Ajustar los pesos de la U-Net |
| Validación | 70 | Elegir la época y los parámetros del post-proceso |
| Prueba | 100 | Comparar los métodos; incluye las 40 imágenes de validación de la etapa 1 |

Solo el 0,38 % de los píxeles de una imagen pertenece a un filamento, y el ancho mediano de un filamento es de unos 11 píxeles. El detalle de los datos está en [`datos/README.md`](datos/README.md).

## Etapa 1: método clásico

La primera etapa usa solo técnicas clásicas, sin aprendizaje ([notebook 01](notebooks/01_baseline_clasico.ipynb)):

| Paso | Operación | Propósito |
|---|---|---|
| 1 | Umbral de Otsu y erosión | Separar el disco solar del fondo y descartar su borde |
| 2 | Cociente entre la imagen y una mediana de ventana grande | Corregir el oscurecimiento hacia el borde del disco |
| 3 | Umbral relativo (`umbral_rel`) | Marcar los píxeles más oscuros que su entorno |
| 4 | Apertura y cierre morfológicos | Eliminar ruido y unir regiones cercanas |
| 5 | Componentes conectadas con área mínima | Obtener una instancia por filamento |

En 40 imágenes de validación obtuvo Dice 0,513, IoU 0,352 y **PQ 0,090** (TP 86, FP 816, FN 239). Ubica buena parte de los píxeles de filamento, pero la PQ es baja por la fragmentación de los filamentos largos, las detecciones espurias y los filamentos tenues que no se detectan. Los resultados de esta etapa están en [`resultados/etapa_1_baseline/`](resultados/etapa_1_baseline/).

## Etapa 2: U-Net y post-proceso

La segunda etapa reemplaza el umbral fijo por una U-Net (Ronneberger et al., 2015) que estima, para cada píxel, la probabilidad de pertenecer a un filamento ([notebook 02](notebooks/02_unet_filamentos.ipynb)).

| Elemento | Valor |
|---|---|
| Arquitectura | U-Net con cuatro reducciones, 16 canales en el primer nivel y BatchNorm; 1 942 289 parámetros ([`modelo.py`](src/filamentos/modelo.py)) |
| Entrada | 1024 x 1024 píxeles, normalizada con la mediana del disco solar |
| Entrenamiento | Recortes de 384 x 384 en lotes de 4, giros y espejo, contraste variable |
| Pérdida | Entropía cruzada binaria más pérdida Dice, por el desbalance de clases |
| Optimizador | Adam, tasa de aprendizaje 0,001, 15 épocas; se guardan los pesos con menor pérdida de validación |
| Tiempo | 161 minutos en CPU, sin GPU ([`scripts/entrenar.py`](scripts/entrenar.py)); la mejor época fue la 13 |

La red clasifica píxeles, pero la competencia evalúa filamentos individuales. Un post-proceso convierte la probabilidad en filamentos: umbral, cierre morfológico para unir tramos de un mismo filamento y componentes conectadas con área mínima. Sus tres parámetros se eligieron en las 70 imágenes de validación con la PQ como criterio, entre 100 combinaciones: umbral 0,8, cierre con un elemento elíptico de 25 píxeles y área mínima de 800 píxeles (a 2048 x 2048). En validación, la PQ pasa de 0,222 con el umbral de 0,5 y sin cierre ni área mínima a 0,315 con esos valores.

## Resultados

Comparación en las 100 imágenes de prueba, a 2048 x 2048 y con el primer anotador como referencia:

| Método | PQ | SQ | F1 | Precision | Recall | AP@0,5 | Dice | IoU | TP | FP | FN |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Clásico (etapa 1) | 0,083 | 0,634 | 0,130 | 0,087 | 0,250 | no aplica | 0,478 | 0,324 | 185 | 1932 | 554 |
| U-Net sin post-proceso | 0,213 | 0,636 | 0,336 | 0,245 | 0,537 | 0,300 | 0,596 | 0,435 | 397 | 1224 | 342 |
| **U-Net con post-proceso** | **0,292** | 0,651 | **0,460** | **0,527** | 0,409 | 0,229 | 0,559 | 0,407 | 302 | 271 | 437 |

PQ, Dice e IoU son promedios por imagen. SQ es la IoU media de los filamentos acertados, y precision, recall y F1 usan los TP, FP y FN sumados en las 100 imágenes. Un filamento cuenta como acierto si su IoU con un filamento anotado es de al menos 0,5. El método clásico no asigna una puntuación a cada filamento, por lo que no tiene AP.

La PQ pasa de 0,083 con el método clásico a 0,292 con la U-Net y el post-proceso; en las 40 imágenes con que se evaluó la etapa 1, de 0,090 a 0,287. La red sola ya mejora la segmentación de píxeles y el recall de filamentos, pero deja muchas detecciones falsas pequeñas. El post-proceso las reduce de 1224 a 271, a cambio de descartar los filamentos más pequeños, y por eso bajan el recall y el AP@0,5. Como referencia, en las 28 imágenes de prueba con dos o más anotadores, el segundo anotador obtiene PQ 0,334 frente al primero, y la U-Net 0,274 en esas mismas imágenes.

La definición de cada métrica y su origen en el curso están en [`docs/metricas.md`](docs/metricas.md). Las métricas por imagen están en [`resultados/etapa_2_unet/metricas_prueba_por_imagen.csv`](resultados/etapa_2_unet/metricas_prueba_por_imagen.csv) y el archivo de envío a Kaggle en [`resultados/etapa_2_unet/submission.csv`](resultados/etapa_2_unet/submission.csv).

## Plataforma Filum

Filum es una aplicación web que usa el modelo entrenado para analizar imágenes H-alfa. Tiene una API en FastAPI y una interfaz en HTML, CSS y JavaScript.

- Analiza imágenes del conjunto de prueba (con métricas frente a la anotación), del test de Kaggle, del archivo público de la red GONG o subidas desde el navegador.
- Muestra la probabilidad, la máscara, los errores frente a la anotación y una tabla con el área y el largo de cada filamento.
- Guarda un historial de análisis, permite comparar dos observaciones y exportar a CSV o a un reporte imprimible.
- Genera alertas configurables por área alta, filamentos extensos, desaparición de un filamento extenso o disminución del área entre observaciones, y calidad de imagen. Cada alerta trae una ficha de decisión (acción recomendada y plazo, recursos, escenarios, escalamiento y evidencia con los datos del análisis) y botones para avisar al equipo por mensaje o por correo; el envío es simulado y queda registrado en la plataforma. También explica qué pasa después de una alerta: quién la revisa, con qué instrumentos se confirma una erupción y quién emite los avisos oficiales.
- Incluye un caso real: con dos observaciones GONG del 29 de septiembre de 2013, antes y después de la erupción de un filamento, la regla de desaparición genera una alerta prioritaria. La plataforma detecta y sigue filamentos; no predice erupciones.

![Detalle de un análisis en Filum](docs/img/filum_analisis.png)

```bash
# Local, sin Docker: interfaz en http://127.0.0.1:8000 y API en /api/docs
powershell -ExecutionPolicy Bypass -File scripts\iniciar_plataforma.ps1   # Windows
sh scripts/iniciar_plataforma.sh                                          # Linux o macOS

# Con Docker: interfaz en http://localhost:8080
cp .env.example .env
docker compose up --build
```

La arquitectura, la API y la configuración están en [`docs/plataforma.md`](docs/plataforma.md).

## Estructura del repositorio

```
.
├── README.md
├── requirements.txt                    librerías y versiones
├── docker-compose.yml                  plataforma con Docker (API e interfaz)
├── datos/                              MAGFiLO 1.0 (Kaggle 2026), sin modificaciones
├── notebooks/
│   ├── 01_baseline_clasico.ipynb       etapa 1: método clásico
│   └── 02_unet_filamentos.ipynb        etapa 2: U-Net, post-proceso y evaluación
├── src/filamentos/                     código común de la etapa 2
│   ├── datos.py                        lectura de imágenes, anotaciones y partición
│   ├── clasico.py                      método de la etapa 1
│   ├── modelo.py                       U-Net
│   ├── postproceso.py                  de probabilidad a filamentos
│   └── metricas.py                     métricas de píxel y de filamento
├── scripts/
│   ├── preparar_datos.py               imágenes y máscaras a 1024 para entrenar
│   ├── entrenar.py                     entrenamiento de la U-Net
│   ├── umbrales_alertas.py             valores por defecto de las alertas de la plataforma
│   └── iniciar_plataforma.ps1 / .sh    plataforma en local
├── modelos/                            pesos y ficha de la U-Net entrenada
├── resultados/
│   ├── etapa_1_baseline/               figuras, métricas y envío de la etapa 1
│   └── etapa_2_unet/                   curvas, métricas, figuras y envío de la etapa 2
├── plataforma/
│   ├── backend/                        API (FastAPI) y su Dockerfile
│   ├── frontend/                       interfaz web y su Dockerfile
│   └── nginx.conf
├── tests/                              pruebas de métricas, post-proceso y API
├── docs/                               métricas y plataforma
└── entregas/
    ├── etapa_1_perfil/                 Perfil de Proyecto (PDF)
    └── etapa_2_informe_final/          Informe final (PDF)
```

## Cómo reproducir

```bash
git clone https://github.com/pierofreundt/solar-filament-segmentation.git
cd solar-filament-segmentation
pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
```

1. **Etapa 1:** ejecutar `notebooks/01_baseline_clasico.ipynb` (unos 5 minutos en CPU).
2. **Entrenamiento (opcional):** los pesos ya están en `modelos/`. Para entrenar de nuevo: `python scripts/preparar_datos.py` y después `python scripts/entrenar.py`.
3. **Etapa 2:** ejecutar `notebooks/02_unet_filamentos.ipynb` (unos 30 minutos en CPU). Regenera los archivos de `resultados/etapa_2_unet/` y agrega el post-proceso a la ficha del modelo.
4. **Pruebas:** `python -m pytest tests -q` y `node --test plataforma/frontend/tests/util.test.mjs`.

## Entregas

| Etapa | Documento | Versión del código |
|---|---|---|
| 1. Perfil de Proyecto | [PDF](entregas/etapa_1_perfil/Perfil_Proyecto_Filamentos_Solares.pdf) | etiqueta [`etapa-1`](https://github.com/pierofreundt/solar-filament-segmentation/tree/etapa-1) |
| 2. Informe final | [PDF](entregas/etapa_2_informe_final/Informe_Final_Filamentos_Solares.pdf) | etiqueta [`etapa-2`](https://github.com/pierofreundt/solar-filament-segmentation/tree/etapa-2) |

## Referencias

1. Earth-Space AI Research Lab. (2026). *Solar Filament Segmentation Challenge 2026*. Kaggle. https://www.kaggle.com/competitions/filament-segmentation-2026
2. Ahmadzadeh, A., Adhyapak, R., Chaurasiya, K., et al. (2024). A dataset of manually annotated filaments from H-alpha observations. *Scientific Data*, 11, 1031. https://doi.org/10.1038/s41597-024-03876-y
3. Ronneberger, O., Fischer, P. y Brox, T. (2015). U-Net: convolutional networks for biomedical image segmentation. *MICCAI 2015*, LNCS 9351, 234-241. https://doi.org/10.1007/978-3-319-24574-4_28
4. Kirillov, A., He, K., Girshick, R., Rother, C. y Dollár, P. (2019). Panoptic segmentation. *CVPR*, 9396-9405. https://doi.org/10.1109/CVPR.2019.00963
5. Milletari, F., Navab, N. y Ahmadi, S.-A. (2016). V-Net: fully convolutional neural networks for volumetric medical image segmentation. *3DV*, 565-571. https://doi.org/10.1109/3DV.2016.79
6. Kingma, D. P. y Ba, J. (2015). Adam: a method for stochastic optimization. *ICLR*. https://arxiv.org/abs/1412.6980

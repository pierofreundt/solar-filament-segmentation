# Plataforma Filum

Filum es la aplicación web del proyecto. Analiza imágenes H-alfa del disco solar con la U-Net de la etapa 2 o con el método clásico de la etapa 1, guarda cada análisis con sus resultados, permite comparar observaciones y genera alertas configurables. Usa el mismo código de `src/filamentos/` que el notebook 02, de modo que una imagen analizada en la plataforma produce los mismos filamentos que en el notebook.

## Componentes

| Componente | Tecnología | Carpeta |
|---|---|---|
| Interfaz web | HTML, CSS y JavaScript (módulos ES), sin librerías externas | `plataforma/frontend/` |
| API | FastAPI y Uvicorn | `plataforma/backend/app/` |
| Modelo y post-proceso | PyTorch y OpenCV | `src/filamentos/` y `modelos/` |
| Almacenamiento | SQLite e imágenes en disco | `plataforma/almacen/` (se crea al iniciar, ignorada por git) |
| Servidor web en Docker | nginx: sirve la interfaz y reenvía `/api/` a la API | `plataforma/nginx.conf` |

```
Navegador  ──  nginx (interfaz)  ──  /api/  ──  FastAPI  ──  U-Net y post-proceso (src/filamentos)
                                                   │
                                                   ├── SQLite: análisis, filamentos, alertas, reglas y notificaciones
                                                   ├── Imágenes de cada análisis
                                                   └── Fuentes: MAGFiLO, imágenes subidas y archivo GONG
```

Sin Docker, la misma API sirve también la interfaz, así que basta un solo proceso.

## Flujo de un análisis

1. Se elige una imagen de una de cuatro fuentes:
   - **Referencia:** las 100 imágenes de prueba de MAGFiLO, con anotación. Son las únicas en las que se calculan métricas.
   - **Demostración:** las 180 imágenes de test de Kaggle, sin anotación.
   - **GONG:** el archivo público de imágenes H-alfa del National Solar Observatory (`https://gong2.nso.edu/HA/hag/`), consultado por fecha. Requiere internet.
   - **Imagen propia:** un archivo JPEG o PNG subido desde el navegador, de 512 a 4096 píxeles por lado y hasta 15 MB.
2. La API lleva la imagen a escala de grises y a 2048 x 2048 y mide su calidad: radio del disco solar y porcentaje de píxeles saturados.
3. La U-Net estima la probabilidad de filamento a 1024 x 1024. La probabilidad se amplía a 2048 x 2048 y el post-proceso elegido en validación (umbral, cierre morfológico y área mínima) la convierte en filamentos.
4. Se mide cada filamento: área, largo, posición y puntuación. En la fuente Referencia se calculan además Dice, IoU, precision, recall, F1 y PQ frente a la anotación.
5. Se evalúan las reglas de alerta y todo queda guardado en la base de datos.

El umbral, el cierre y el área mínima se pueden cambiar en cada análisis desde la pantalla Analizar. La probabilidad se guarda, así que la interfaz muestra en el momento cómo cambia la máscara al mover el umbral.

## Pantallas

| Pantalla | Contenido |
|---|---|
| Panel | Totales, estado del modelo, área detectada en el tiempo, análisis por fuente y alertas recientes |
| Analizar | Selección de la imagen, parámetros del post-proceso y visor con cinco vistas: superposición, original, probabilidad, máscara y errores frente a la anotación (esta última solo en Referencia) |
| Historial | Lista filtrable de análisis, exportación a CSV, borrado y comparación de dos análisis |
| Análisis | Detalle de un análisis: filamentos, indicadores, métricas frente a la anotación, alertas con los pasos a seguir y reporte imprimible |
| Alertas | Cuatro pestañas: alertas generadas, con los pasos a seguir y botones para avisar al equipo por mensaje o por correo; notificaciones registradas; configuración de las reglas; y cadena de respuesta ante una alerta |
| Modelo | Ficha del modelo, curvas de entrenamiento y métricas en el conjunto de prueba |
| Institucional | Problema, aplicaciones, arquitectura, limitaciones y trabajo futuro |

## Alertas

Las reglas se configuran en la pantalla Alertas (activación y valor). Los valores por defecto de área y largo son el percentil 95 de las anotaciones de entrenamiento, medido con las mismas funciones que aplica la plataforma a una imagen analizada; `python scripts/umbrales_alertas.py` los recalcula. El largo de un filamento es el lado mayor del rectángulo de área mínima que lo contiene, porque una detección no trae línea central.

| Regla | Tipo | Se activa cuando | Valor por defecto |
|---|---|---|---|
| Área filamentaria alta | Detección | El área detectada supera un porcentaje del disco | 1,5 % (percentil 95 de las anotaciones de entrenamiento) |
| Filamento extenso | Detección | Algún filamento supera un largo dado | 270 Mm (percentil 95 de los filamentos anotados) |
| Disminución del área | Seguimiento | El área baja al menos un porcentaje respecto del análisis anterior del mismo método, dentro de una ventana de horas | 50 % en 6 horas |
| Calidad insuficiente | Calidad | El disco está incompleto o más del 5 % de los píxeles está saturado | radio relativo mínimo de 0,8 |
| Presencia de filamentos | Detección | Hay al menos un número dado de filamentos | 1 (desactivada) |

La plataforma **detecta** filamentos y **sigue** su área entre observaciones. **No predice** erupciones: la desaparición rápida de un filamento puede acompañar a una erupción, pero también puede deberse a nubes o a la calidad de la imagen, por lo que esa alerta pide revisión humana.

Cada alerta indica qué significa y los pasos para revisarla. La pantalla Alertas muestra además la cadena de respuesta: la plataforma detecta y avisa; un observador revisa la imagen y la compara con una observación cercana de otra estación GONG; si el filamento desapareció de verdad, la erupción se confirma con imágenes de ultravioleta extremo (SDO) y con coronógrafos (SOHO LASCO); y, si sale una eyección de masa coronal hacia la Tierra, los centros oficiales de clima espacial (NOAA SWPC y el servicio de la ESA) emiten los avisos de tormenta geomagnética. Los operadores de satélites, de redes eléctricas y de GNSS actúan con esos avisos, no con una alerta de Filum. Los textos están en `plataforma/frontend/js/protocolo.js`.

Desde cada alerta se puede mandar un mensaje corto al canal del equipo de guardia o escribir un correo al responsable del monitoreo. El texto se arma con los datos de la alerta y sus pasos, y se puede editar antes de enviarlo. El envío es simulado: la API lo guarda en la tabla `notificaciones` y la pestaña Notificaciones lo muestra, pero no sale ningún correo ni mensaje. En una instalación real, en ese punto se conectaría un servidor de correo o un servicio de mensajería. Los destinatarios de ejemplo, `monitoreo.solar@example.org` y `#monitoreo-solar`, usan un dominio reservado para ejemplos.

Si todavía no hay alertas, la pestaña Alertas ofrece analizar una imagen de ejemplo de la fuente Referencia que, con los valores por defecto de las reglas, genera una alerta. Es un análisis real con la U-Net: queda en el Historial y la alerta sale de las mismas reglas que cualquier otro análisis. La imagen está definida en `plataforma/frontend/js/protocolo.js` (`EJEMPLO_ALERTA`). Con los valores por defecto, 4 de las 100 imágenes de la fuente Referencia generan alguna alerta al analizarlas con la U-Net: 3 por filamento extenso y 1 por área alta y filamento extenso.

## API

La documentación interactiva (OpenAPI) está en `/api/docs`.

| Método | Ruta | Uso |
|---|---|---|
| GET | `/api/salud` | Estado del modelo y de la base de datos |
| GET | `/api/modelo` | Ficha del modelo, historial de entrenamiento y métricas de prueba |
| GET | `/api/resumen` | Datos del panel |
| GET | `/api/fuentes` | Fuentes de imágenes disponibles |
| GET | `/api/fuentes/{fuente}/imagenes` | Imágenes de una fuente (GONG por fecha) |
| GET | `/api/fuentes/{fuente}/imagenes/{nombre}/miniatura` | Miniatura de una imagen |
| POST | `/api/subidas` | Sube una imagen (cuerpo binario, nombre en la cabecera `X-Nombre-Archivo`) |
| POST | `/api/analisis` | Analiza una imagen: fuente, nombre, método y parámetros opcionales |
| GET | `/api/analisis` | Historial con filtros y paginación |
| GET | `/api/analisis.csv` | Historial en CSV |
| GET | `/api/analisis/{id}` | Detalle de un análisis |
| DELETE | `/api/analisis/{id}` | Borra un análisis y sus archivos |
| GET | `/api/analisis/{id}/archivos/{archivo}` | Imagen original, probabilidad, máscara, superposición o referencia |
| GET | `/api/analisis/{id}/filamentos.csv` | Filamentos del análisis en CSV |
| GET | `/api/analisis/{id}/reporte` | Reporte HTML imprimible |
| GET | `/api/alertas` | Alertas (todas o solo pendientes) |
| PATCH | `/api/alertas/{id}` | Marca una alerta como revisada |
| POST | `/api/alertas/{id}/notificaciones` | Registra el aviso de una alerta por correo o por mensaje (simulado: no envía nada) |
| GET | `/api/notificaciones` | Notificaciones registradas |
| GET | `/api/reglas` | Reglas de alerta |
| PUT | `/api/reglas/{id}` | Cambia una regla |

Los errores devuelven un JSON con el campo `detalle`: 400 para nombres de archivo no válidos, 404 si el análisis o la imagen no existen, 413 si la subida supera el tamaño máximo, 422 para parámetros fuera de rango o imágenes no admitidas y 503 si el archivo GONG no responde.

## Ejecución

### Local, sin Docker

Requiere Python 3.12 y las librerías de `requirements.txt`, desde la raíz del repositorio:

```bash
pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
powershell -ExecutionPolicy Bypass -File scripts\iniciar_plataforma.ps1   # Windows
sh scripts/iniciar_plataforma.sh                                          # Linux o macOS
```

La interfaz queda en http://127.0.0.1:8000 y la documentación de la API en http://127.0.0.1:8000/api/docs.

### Con Docker

```bash
cp .env.example .env
docker compose up --build
```

La interfaz queda en http://localhost:8080; si ese puerto está ocupado, se elige otro con la variable `FILUM_PUERTO` del archivo `.env`. El contenedor `api` lee los datos de `datos/` en modo solo lectura y guarda la base de datos en el volumen `almacen`, que se conserva entre reinicios.

Prueba del 7 de diciembre de 2026 en la laptop de desarrollo: la primera construcción tarda unos 10 minutos, sobre todo por la descarga de PyTorch; la imagen del backend ocupa 1,72 GB (incluye PyTorch para CPU y el modelo) y la de la interfaz, 101 MB. El backend queda sano en unos 30 segundos. A través de nginx, el análisis de la imagen de referencia `20140128174554Bh.jpeg` da los mismos 11 filamentos y PQ 0,280 que fuera de Docker, y el contenedor descarga y analiza observaciones de GONG. En esa prueba la CPU estaba compartida con otros programas y un análisis con la U-Net tomó de 7 a 14 segundos; fuera de Docker y con la misma carga, unos 7.

### Configuración

| Variable | Uso | Valor por defecto |
|---|---|---|
| `FILUM_PUERTO` | Puerto de la interfaz en Docker | 8080 |
| `FILUM_HILOS` | Hilos de CPU para la inferencia | 4 |
| `FILUM_GONG_HABILITADO` | Consultar el archivo GONG | true |
| `FILUM_MAX_MB_SUBIDA` | Tamaño máximo de una imagen subida | 15 |
| `FILUM_NIVEL_LOG` | Nivel de los logs | INFO |
| `FILUM_DIR_DATOS`, `FILUM_DIR_MODELOS`, `FILUM_DIR_RESULTADOS`, `FILUM_DIR_ALMACEN` | Carpetas de datos, modelo, métricas y almacenamiento | rutas del repositorio |

Los logs se escriben en consola y en `plataforma/almacen/logs/plataforma.log`.

## Pruebas

```bash
python -m pytest tests -q
node --test plataforma/frontend/tests/util.test.mjs
```

Las pruebas de Python cubren las métricas (incluido el ejemplo de S11), el post-proceso y la API completa con un almacenamiento temporal; las de JavaScript, las funciones de formato y cálculo de la interfaz.

## Limitaciones

- La inferencia corre en CPU: en la computadora de desarrollo (Intel Core i7 de 4 núcleos) un análisis con la U-Net toma unos 2 segundos, y unos 3 si incluye la descarga de una observación GONG. El backend ocupa cerca de 1 GB de RAM.
- No hay usuarios ni autenticación. Está pensada para uso local o dentro de una red interna.
- La U-Net atiende un análisis a la vez: si llegan dos, el segundo espera a que termine el primero.
- El largo en megámetros es aproximado: usa el radio del disco medido en la imagen y el radio solar nominal.
- El modelo se entrenó con imágenes GONG. Imágenes de otros telescopios o con otro procesamiento pueden dar resultados peores.

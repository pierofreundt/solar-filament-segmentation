"""API de Filum. Documentación interactiva en /api/docs.

Para correrla en local, desde la raíz del repositorio:
    scripts/iniciar_plataforma.ps1   (Windows)
    scripts/iniciar_plataforma.sh    (Linux o macOS)
"""

import csv
import io
import logging
from contextlib import asynccontextmanager
from typing import Literal, Optional
from urllib.parse import unquote

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from filamentos.metricas import evaluar_imagen

from . import VERSION, alertas, almacen, config, imagenes, recomendaciones, reporte
from .fuentes import catalogo
from .inferencia import servicio

log = logging.getLogger("filum.api")

ARCHIVOS_ANALISIS = {"original.jpg", "probabilidad.png", "mascara.png", "superposicion.png",
                     "referencia.png", "miniatura.jpg"}


@asynccontextmanager
async def ciclo_de_vida(app):
    config.configurar_logs()
    almacen.iniciar()
    servicio.cargar()
    log.info("Filum %s listo. Almacén en %s", VERSION, config.DIR_ALMACEN)
    yield


app = FastAPI(
    title="Filum API",
    version=VERSION,
    description="Detección y seguimiento de filamentos solares en imágenes H-alfa con una U-Net.",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
    lifespan=ciclo_de_vida,
)


# Errores en un formato único: {"detalle": "..."} ----------------------------------

@app.exception_handler(HTTPException)
async def error_http(request, exc):
    return JSONResponse(status_code=exc.status_code, content={"detalle": exc.detail})


@app.exception_handler(RequestValidationError)
async def error_validacion(request, exc):
    campos = []
    for e in exc.errors():
        campos.append(".".join(str(x) for x in e["loc"] if x != "body") + ": " + e["msg"])
    return JSONResponse(status_code=422, content={"detalle": "Datos no válidos", "campos": campos})


# Modelos de entrada ------------------------------------------------------------

class SolicitudAnalisis(BaseModel):
    fuente: Literal["referencia", "demostracion", "gong", "subida"]
    nombre: str = Field(min_length=5, max_length=120)
    metodo: Literal["unet", "clasico"] = "unet"
    umbral: Optional[float] = Field(default=None, ge=0.05, le=0.95)
    k_cierre: Optional[int] = Field(default=None, ge=0, le=41)
    area_min: Optional[int] = Field(default=None, ge=0, le=20000)


class CambioRegla(BaseModel):
    activa: bool
    valor: float = Field(ge=0, le=100000)
    extra: Optional[float] = Field(default=None, ge=0, le=1000)


class CambioAlerta(BaseModel):
    revisada: bool


class Notificacion(BaseModel):
    canal: Literal["correo", "mensaje"]
    destinatario: str = Field(min_length=3, max_length=200)
    asunto: str = Field(default="", max_length=200)
    mensaje: str = Field(min_length=1, max_length=4000)


# Estado ----------------------------------------------------------------------------

@app.get("/api/salud", tags=["estado"])
def salud():
    try:
        with almacen.conexion() as con:
            con.execute("SELECT 1")
        bd = True
    except Exception:  # noqa: BLE001
        bd = False
    estado = "ok" if servicio.listo and bd else "degradado"
    return {"estado": estado, "version": VERSION, "modelo_cargado": servicio.listo,
            "error_modelo": servicio.error, "base_de_datos": bd, "gong_habilitado": config.GONG_HABILITADO}


@app.get("/api/modelo", tags=["estado"])
def modelo():
    historial = []
    ruta = config.DIR_RESULTADOS / "historial_entrenamiento.csv"
    if ruta.exists():
        with open(ruta, encoding="utf-8") as fh:
            for fila in csv.DictReader(fh):
                historial.append({k: float(v) for k, v in fila.items()})
    return {"cargado": servicio.listo, "ficha": servicio.ficha, "metricas_prueba": servicio.metricas_prueba,
            "postproceso": servicio.parametros_operacion(), "historial": historial}


@app.get("/api/resumen", tags=["estado"])
def resumen():
    datos = almacen.resumen()
    _, ultimos = almacen.listar_analisis(limite=6)
    datos["ultimos"] = ultimos
    datos["alertas_recientes"] = almacen.listar_alertas(limite=6)
    datos["modelo_cargado"] = servicio.listo
    datos["metricas_prueba"] = servicio.metricas_prueba
    datos["situacion"] = recomendaciones.situacion()
    return datos


# Fuentes de imágenes ---------------------------------------------------------------

@app.get("/api/fuentes", tags=["imágenes"])
def fuentes():
    return catalogo.resumen_fuentes()


@app.get("/api/fuentes/{fuente}/imagenes", tags=["imágenes"])
def imagenes_de_fuente(fuente: str, fecha: Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")):
    try:
        return {"fuente": fuente, "imagenes": catalogo.listar(fuente, fecha)}
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except ConnectionError as exc:
        raise HTTPException(503, str(exc))
    except FileNotFoundError:
        raise HTTPException(404, "No se encontraron los datos de esta fuente")


@app.get("/api/fuentes/{fuente}/imagenes/{nombre}/miniatura", tags=["imágenes"])
def miniatura(fuente: str, nombre: str, lado: Literal[320, 1024] = 320):
    """Vista reducida de una imagen: 320 px para la galería, 1024 px para el visor."""
    try:
        contenido = catalogo.miniatura(fuente, nombre, lado)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except FileNotFoundError:
        raise HTTPException(404, "Imagen no encontrada")
    except ConnectionError as exc:
        raise HTTPException(503, str(exc))
    return Response(contenido, media_type="image/jpeg", headers={"Cache-Control": "max-age=86400"})


@app.post("/api/subidas", tags=["imágenes"], status_code=201)
async def subir(request: Request):
    """Recibe el archivo como cuerpo binario de la petición (JPEG o PNG).

    El nombre original va en la cabecera X-Nombre-Archivo. Así no hace falta
    una librería adicional para formularios multiparte.
    """
    largo = request.headers.get("content-length")
    if largo and int(largo) > config.MAX_MB_SUBIDA * 1024 * 1024:
        raise HTTPException(413, f"El archivo supera el máximo de {config.MAX_MB_SUBIDA:.0f} MB")
    contenido = await request.body()
    nombre = unquote(request.headers.get("x-nombre-archivo", "imagen"))
    try:
        return catalogo.guardar_subida(contenido, nombre)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


# Análisis ----------------------------------------------------------------------------

@app.post("/api/analisis", tags=["análisis"], status_code=201)
def crear_analisis(solicitud: SolicitudAnalisis):
    try:
        gris, meta = catalogo.leer(solicitud.fuente, solicitud.nombre)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc) or "Imagen no encontrada")
    except ConnectionError as exc:
        raise HTTPException(503, str(exc))
    except OSError as exc:
        log.warning("No se pudo obtener la imagen %s: %s", solicitud.nombre, exc)
        raise HTTPException(503, "No fue posible obtener la imagen desde la fuente")

    try:
        resultado = servicio.analizar(gris, solicitud.metodo, solicitud.umbral, solicitud.k_cierre,
                                      solicitud.area_min)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc))

    lab_ref = None
    metricas_ref = None
    if solicitud.fuente == "referencia":
        lab_ref = catalogo.referencia(solicitud.nombre)
        if lab_ref is not None:
            puntuaciones = [f["puntuacion"] for f in resultado["filamentos"]]
            if resultado["metodo"] == "clasico":
                puntuaciones = None
            fila, _, _ = evaluar_imagen(resultado["lab"], lab_ref, puntuaciones)
            metricas_ref = fila

    nombre_modelo = "U-Net" if resultado["metodo"] == "unet" else "Clásico etapa 1"
    analisis_id = almacen.guardar_analisis(meta, resultado, nombre_modelo, metricas_ref)
    imagenes.guardar_archivos(almacen.carpeta_analisis(analisis_id), resultado, lab_ref)
    generadas = alertas.evaluar(analisis_id, meta, resultado)
    log.info("Análisis #%d: %s/%s, %d filamentos, %d alertas, %.1f s", analisis_id, solicitud.fuente,
             solicitud.nombre, resultado["indicadores"]["n_filamentos"], len(generadas),
             resultado["indicadores"]["duracion_s"])
    return almacen.obtener_analisis(analisis_id)


@app.get("/api/analisis", tags=["análisis"])
def historial(limite: int = Query(default=50, ge=1, le=500), desplazamiento: int = Query(default=0, ge=0),
              fuente: Optional[str] = None, metodo: Optional[str] = None):
    total, filas = almacen.listar_analisis(limite, desplazamiento, fuente, metodo)
    return {"total": total, "analisis": filas}


@app.get("/api/analisis.csv", tags=["análisis"])
def historial_csv():
    _, filas = almacen.listar_analisis(limite=100000)
    salida = io.StringIO()
    campos = ["id", "creado", "fuente", "nombre", "nombre_original", "fecha_obs", "sitio", "metodo",
              "n_filamentos", "area_pct_disco", "largo_max_mm", "puntuacion_media", "duracion_s", "n_alertas"]
    w = csv.DictWriter(salida, fieldnames=campos, extrasaction="ignore")
    w.writeheader()
    w.writerows(filas)
    return Response(salida.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=historial_filum.csv"})


def _analisis_o_404(analisis_id):
    datos = almacen.obtener_analisis(analisis_id)
    if datos is None:
        raise HTTPException(404, "Análisis no encontrado")
    return datos


@app.get("/api/analisis/{analisis_id}", tags=["análisis"])
def ver_analisis(analisis_id: int):
    return _analisis_o_404(analisis_id)


@app.delete("/api/analisis/{analisis_id}", tags=["análisis"], status_code=204)
def borrar_analisis(analisis_id: int):
    if not almacen.eliminar_analisis(analisis_id):
        raise HTTPException(404, "Análisis no encontrado")
    log.info("Análisis #%d eliminado", analisis_id)
    return Response(status_code=204)


@app.get("/api/analisis/{analisis_id}/archivos/{archivo}", tags=["análisis"])
def archivo_analisis(analisis_id: int, archivo: str, descargar: bool = False):
    if archivo not in ARCHIVOS_ANALISIS:
        raise HTTPException(400, "Archivo no válido")
    ruta = config.DIR_ALMACEN / "analisis" / str(analisis_id) / archivo
    if not ruta.exists():
        raise HTTPException(404, "Archivo no disponible para este análisis")
    nombre = f"analisis_{analisis_id}_{archivo}" if descargar else None
    return FileResponse(ruta, filename=nombre, headers={"Cache-Control": "max-age=3600"})


@app.get("/api/analisis/{analisis_id}/filamentos.csv", tags=["análisis"])
def filamentos_csv(analisis_id: int):
    datos = _analisis_o_404(analisis_id)
    salida = io.StringIO()
    campos = ["numero", "area_px", "largo_px", "ancho_px", "largo_mm", "centro_x", "centro_y", "puntuacion"]
    w = csv.DictWriter(salida, fieldnames=campos, extrasaction="ignore")
    w.writeheader()
    w.writerows(datos["filamentos"])
    return Response(salida.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=filamentos_analisis_{analisis_id}.csv"})


@app.get("/api/analisis/{analisis_id}/reporte", tags=["análisis"], response_class=HTMLResponse)
def reporte_html(analisis_id: int):
    datos = _analisis_o_404(analisis_id)
    carpeta = config.DIR_ALMACEN / "analisis" / str(analisis_id)
    return reporte.generar(datos, carpeta, servicio.ficha, servicio.metricas_prueba)


# Alertas y reglas --------------------------------------------------------------------

@app.get("/api/alertas", tags=["alertas"])
def ver_alertas(pendientes: bool = False, limite: int = Query(default=100, ge=1, le=1000)):
    lista = almacen.listar_alertas(pendientes, limite)
    for alerta in lista:
        alerta["recomendacion"] = recomendaciones.resumen(alerta)   # acción, prioridad y plazo
    return lista


@app.get("/api/alertas/{alerta_id}/recomendacion", tags=["alertas"])
def ver_recomendacion(alerta_id: int):
    """Ficha de decisión: situación, acción recomendada, recursos, escalamiento, escenarios y evidencia."""
    ficha = recomendaciones.recomendar(alerta_id, servicio.metricas_prueba)
    if ficha is None:
        raise HTTPException(404, "Alerta no encontrada")
    return ficha


@app.patch("/api/alertas/{alerta_id}", tags=["alertas"])
def cambiar_alerta(alerta_id: int, cambio: CambioAlerta):
    if not almacen.marcar_alerta(alerta_id, cambio.revisada):
        raise HTTPException(404, "Alerta no encontrada")
    return {"id": alerta_id, "revisada": cambio.revisada}


@app.post("/api/alertas/{alerta_id}/notificaciones", tags=["alertas"], status_code=201)
def notificar_alerta(alerta_id: int, notificacion: Notificacion):
    """Simula el aviso de una alerta por correo o por mensaje: lo registra, pero no envía nada."""
    registro = almacen.guardar_notificacion(alerta_id, notificacion.canal, notificacion.destinatario.strip(),
                                            notificacion.asunto.strip(), notificacion.mensaje.strip())
    if registro is None:
        raise HTTPException(404, "Alerta no encontrada")
    log.info("Notificación simulada #%d de la alerta #%d (%s a %s): no se envió nada", registro["id"],
             alerta_id, notificacion.canal, notificacion.destinatario)
    registro["simulada"] = True
    return registro


@app.get("/api/notificaciones", tags=["alertas"])
def ver_notificaciones(limite: int = Query(default=200, ge=1, le=1000)):
    return almacen.listar_notificaciones(limite)


@app.get("/api/reglas", tags=["alertas"])
def ver_reglas():
    reglas = alertas.reglas_vigentes()
    for regla in reglas:
        regla["guia"] = recomendaciones.guia_regla(regla["id"])
    return reglas


@app.put("/api/reglas/{regla_id}", tags=["alertas"])
def cambiar_regla(regla_id: str, cambio: CambioRegla):
    if regla_id not in alertas.REGLAS:
        raise HTTPException(404, "Regla no encontrada")
    almacen.guardar_regla(regla_id, cambio.activa, cambio.valor, cambio.extra)
    log.info("Regla %s actualizada: activa=%s valor=%s extra=%s", regla_id, cambio.activa, cambio.valor,
             cambio.extra)
    for regla in alertas.reglas_vigentes():
        if regla["id"] == regla_id:
            regla["guia"] = recomendaciones.guia_regla(regla_id)
            return regla


# Interfaz web (solo si la carpeta existe: uso local sin Docker) ------------------------------

# Igual que en nginx.conf: los módulos JavaScript y la hoja de estilos se revalidan en cada carga.
# Sin esto, después de actualizar los archivos el navegador puede seguir usando la versión anterior.
@app.middleware("http")
async def revalidar_js_y_css(request: Request, call_next):
    respuesta = await call_next(request)
    if request.url.path.endswith((".js", ".css")):    # endswith con tupla: termina en .js o en .css
        respuesta.headers["Cache-Control"] = "no-cache"
    return respuesta


if (config.DIR_FRONTEND / "index.html").exists():
    app.mount("/", StaticFiles(directory=config.DIR_FRONTEND, html=True), name="frontend")

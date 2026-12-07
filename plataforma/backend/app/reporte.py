"""Reporte imprimible de un análisis (HTML). Desde el navegador se guarda como PDF."""

import base64
from html import escape

NOMBRES_FUENTE = {
    "referencia": "Prueba con anotación (MAGFiLO)",
    "demostracion": "Demostración (MAGFiLO, prueba de Kaggle)",
    "gong": "Archivo GONG en línea (NSO)",
    "subida": "Imagen cargada por el usuario",
}


def _num(valor, decimales=2):
    if valor is None:
        return "no disponible"
    return f"{valor:,.{decimales}f}".replace(",", " ").replace(".", ",")


def _fila(etiqueta, valor):
    return f"<tr><th>{escape(etiqueta)}</th><td>{valor}</td></tr>"


def generar(analisis, carpeta, ficha_modelo, metricas_modelo):
    imagen = base64.b64encode((carpeta / "superposicion.png").read_bytes()).decode("ascii")
    ind = analisis["indicadores"]
    cal = analisis["calidad"]
    par = analisis["parametros"]
    metodo = "U-Net (etapa 2)" if analisis["metodo"] == "unet" else "Método clásico (etapa 1)"

    datos_imagen = "".join([
        _fila("Archivo", escape(analisis.get("nombre_original") or analisis["nombre"])),
        _fila("Fuente", escape(NOMBRES_FUENTE.get(analisis["fuente"], analisis["fuente"]))),
        _fila("Procedencia", escape(analisis.get("procedencia") or "no indicada")),
        _fila("Observación (UTC)", escape(analisis.get("fecha_obs") or "no indicada")),
        _fila("Estación", escape(analisis.get("sitio") or "no indicada")),
        _fila("Análisis realizado", escape(analisis["creado"].replace("T", " "))),
    ])
    if analisis["metodo"] == "unet":
        texto_par = (f"umbral {_num(par.get('umbral'))}, cierre {par.get('k_cierre')} px, "
                     f"área mínima {par.get('area_min')} px")
    else:
        texto_par = f"umbral relativo {_num(par.get('umbral_rel'))}"
    datos_modelo = "".join([
        _fila("Método", metodo),
        _fila("Parámetros", texto_par),
        _fila("Época elegida", str(ficha_modelo.get("epoca_elegida", "no disponible"))
              if analisis["metodo"] == "unet" else "no aplica"),
    ])
    indicadores = "".join([
        _fila("Filamentos detectados", str(ind["n_filamentos"])),
        _fila("Área filamentaria", f"{_num(ind['area_pct_disco'])} % del disco"),
        _fila("Filamento más largo", f"{_num(ind.get('largo_max_mm'), 0)} Mm (aproximado)"),
        _fila("Puntuación media de la red", _num(ind.get("puntuacion_media"))),
        _fila("Radio relativo del disco", _num(cal["radio_disco_rel"])),
        _fila("Píxeles saturados", f"{_num(cal['saturados_pct'], 1)} %"),
        _fila("Tiempo de cálculo", f"{_num(ind['duracion_s'], 1)} s en CPU"),
    ])

    filas_fil = ""
    for f in analisis["filamentos"][:40]:
        filas_fil += (f"<tr><td>{f['numero']}</td><td>{f['area_px']}</td><td>{_num(f['largo_px'], 0)}</td>"
                      f"<td>{_num(f['largo_mm'], 0)}</td><td>{_num(f['puntuacion'])}</td></tr>")
    if not filas_fil:
        filas_fil = '<tr><td colspan="5">Sin filamentos detectados.</td></tr>'

    alertas = ""
    for a in analisis["alertas"]:
        alertas += f"<li><strong>{escape(a['titulo'])}.</strong> {escape(a['detalle'])}</li>"
    if not alertas:
        alertas = "<li>Ninguna regla activa se cumplió.</li>"

    comparacion = ""
    m = analisis.get("metricas_ref")
    if m:
        comparacion = f"""
        <h2>Comparación con la anotación de referencia</h2>
        <p>La imagen pertenece al conjunto de prueba del proyecto y tiene una máscara anotada por especialistas.
        Estas cifras corresponden solo a esta imagen.</p>
        <table class="datos">
          {_fila("Dice (píxeles)", _num(m['dice'], 3))}
          {_fila("IoU (píxeles)", _num(m['iou'], 3))}
          {_fila("Filamentos: TP, FP, FN", f"{m['tp']}, {m['fp']}, {m['fn']}")}
          {_fila("Precision y recall (filamentos, IoU 0,5)", f"{_num(m['precision'], 3)} y {_num(m['recall'], 3)}")}
          {_fila("F1 y PQ", f"{_num(m['f1'], 3)} y {_num(m['pq'], 3)}")}
        </table>"""

    evaluacion = ""
    if metricas_modelo.get("unet"):
        mu = metricas_modelo["unet"]
        evaluacion = (f"<p class='nota'>Desempeño del modelo medido en {metricas_modelo.get('n_imagenes', 100)} "
                      f"imágenes de prueba con anotación: PQ {_num(mu.get('pq'), 3)}, F1 {_num(mu.get('f1'), 3)}, "
                      f"Dice {_num(mu.get('dice'), 3)}. Los indicadores de este reporte describen la detección en "
                      f"una imagen; no son métricas de exactitud, porque sin anotación no hay con qué comparar.</p>")

    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<title>Reporte de análisis #{analisis['id']}</title>
<style>
  @page {{ size: A4; margin: 16mm 15mm; }}
  body {{ font-family: "Segoe UI", -apple-system, Helvetica, Arial, sans-serif; color: #1d2330; font-size: 12px;
         max-width: 820px; margin: 24px auto; line-height: 1.5; }}
  header {{ display: flex; justify-content: space-between; align-items: baseline;
            border-bottom: 1px solid #d9dde5; padding-bottom: 8px; margin-bottom: 16px; }}
  header h1 {{ font-size: 18px; margin: 0; color: #0b1f3a; }}
  header span {{ color: #5b6475; }}
  h2 {{ font-size: 13px; color: #0b1f3a; margin: 18px 0 6px; }}
  .rejilla {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }}
  img {{ width: 100%; border-radius: 6px; }}
  table {{ border-collapse: collapse; width: 100%; }}
  .datos th {{ text-align: left; font-weight: 500; color: #5b6475; width: 46%; padding: 3px 6px 3px 0; }}
  .datos td {{ padding: 3px 0; }}
  .lista th, .lista td {{ border-bottom: 1px solid #e6e9ef; padding: 3px 6px; text-align: right;
                          font-variant-numeric: tabular-nums; }}
  .lista th:first-child, .lista td:first-child {{ text-align: left; }}
  .leyenda {{ color: #5b6475; font-size: 11px; }}
  .nota {{ color: #5b6475; font-size: 11px; border-top: 1px solid #e6e9ef; padding-top: 8px; margin-top: 18px; }}
  ul {{ padding-left: 18px; margin: 4px 0; }}
  @media print {{ body {{ margin: 0; }} }}
</style></head>
<body>
<header><h1>Filum, reporte de análisis #{analisis['id']}</h1><span>Filamentos solares en H-alfa</span></header>
<div class="rejilla">
  <div>
    <img src="data:image/png;base64,{imagen}" alt="Filamentos detectados">
    <p class="leyenda">Naranja: filamentos detectados, numerados como en la tabla.
    {"Azul: anotación de referencia." if m else ""}</p>
  </div>
  <div>
    <h2>Imagen</h2><table class="datos">{datos_imagen}</table>
    <h2>Modelo</h2><table class="datos">{datos_modelo}</table>
    <h2>Indicadores de la detección</h2><table class="datos">{indicadores}</table>
  </div>
</div>
<h2>Alertas</h2><ul>{alertas}</ul>
{comparacion}
<h2>Filamentos detectados</h2>
<table class="lista"><thead><tr><th>N.º</th><th>Área (px)</th><th>Largo (px)</th><th>Largo (Mm)</th>
<th>Puntuación</th></tr></thead><tbody>{filas_fil}</tbody></table>
<p class="leyenda">Medidas en píxeles de la imagen de 2048 x 2048. El largo en megámetros es aproximado: usa el radio
del disco detectado y no corrige la proyección cerca del borde. La puntuación es la probabilidad media que asigna la red
a los píxeles del filamento; no está calibrada.</p>
{evaluacion}
</body></html>"""

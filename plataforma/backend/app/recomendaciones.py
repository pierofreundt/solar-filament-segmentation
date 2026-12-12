"""Ficha de decisión de cada alerta: qué pasó, qué conviene hacer, con qué recursos y con qué evidencia.

Las recomendaciones salen de reglas explicables, escritas a partir de la cadena de respuesta del clima
espacial: Filum detecta, una persona revisa, otros instrumentos confirman y los centros oficiales avisan.
No hay un modelo que decida: cada texto está escrito para su regla y se completa con los números reales
del análisis. Nunca se recomiendan medidas operativas (mover satélites, posponer maniobras) a partir de
una alerta de Filum sola: eso lo deciden los operadores con un aviso oficial de tormenta geomagnética.
"""

from datetime import datetime

from . import almacen
from .alertas import SATURADOS_MAX_PCT, reglas_vigentes, tiempo_entre

ENLACES = {
    "sdo": "https://sdo.gsfc.nasa.gov/data/",
    "soho": "https://soho.nascom.nasa.gov/data/realtime-images.html",
    "swpc": "https://www.swpc.noaa.gov",
}

# Quién decide en cada nivel. Una alerta empieza en un nivel y sube solo si se cumple la condición de su guía.
ESCALAMIENTO = [
    {"nivel": 1, "quien": "Analista de turno",
     "rol": "Revisa la imagen en Filum y descarta nubes, mala calidad o errores del modelo."},
    {"nivel": 2, "quien": "Responsable del monitoreo solar",
     "rol": "Confirma o descarta el evento con otros instrumentos (SDO y SOHO LASCO) y decide si se escala."},
    {"nivel": 3, "quien": "Coordinación de operaciones",
     "rol": "Con una erupción confirmada y una eyección hacia la Tierra, sigue los avisos oficiales (NOAA SWPC "
            "o ESA) y prepara a las áreas expuestas."},
    {"nivel": 4, "quien": "Operadores de sistemas expuestos",
     "rol": "Satélites, redes eléctricas, GNSS y radio HF actúan con el aviso oficial de tormenta geomagnética: "
            "posponen maniobras, pasan equipos a modo seguro o recalculan órbitas bajas."},
]

# Prioridad según el nivel de la alerta. Los plazos son una política de trabajo propuesta, no un dato físico.
PRIORIDAD = {
    "prioritaria": {"codigo": "P1", "plazo": "En la próxima hora",
                    "motivo": "Una eyección aparece en los coronógrafos en las horas siguientes a una erupción: "
                              "revisar pronto permite confirmarla o descartarla a tiempo."},
    "atencion": {"codigo": "P2", "plazo": "En el día",
                 "motivo": "Es algo fuera de lo común en una imagen, sin un cambio brusco: no hay urgencia."},
    "informativa": {"codigo": "P3", "plazo": "Sin plazo", "motivo": "Solo deja registro."},
}

RECURSOS = {
    "analista": {"recurso": "Analista de turno", "uso": "Revisión visual en Filum, de unos minutos.", "enlace": None},
    "gong": {"recurso": "Red GONG, otra estación",
             "uso": "Una observación de la misma hora tomada en otro sitio; se analiza desde Analizar.", "enlace": None},
    "sdo": {"recurso": "SDO/AIA, ultravioleta extremo (304 y 193 Å)",
            "uso": "Muestra si el material del filamento se elevó y si quedó una zona oscura en la corona.",
            "enlace": ENLACES["sdo"]},
    "lasco": {"recurso": "SOHO LASCO C2 y C3 (coronógrafo)",
              "uso": "Muestra si salió una eyección de masa coronal y hacia dónde; un halo completo indica que "
                     "puede venir hacia la Tierra.", "enlace": ENLACES["soho"]},
    "responsable": {"recurso": "Responsable del monitoreo solar",
                    "uso": "Confirma o descarta el evento y decide si se escala.", "enlace": None},
    "oficial": {"recurso": "Avisos de NOAA SWPC o de la ESA",
                "uso": "Pronóstico oficial de llegada e intensidad de una tormenta geomagnética.",
                "enlace": ENLACES["swpc"]},
}

# Guía de cada regla. nivel_actual: nivel de escalamiento que actúa apenas aparece la alerta.
GUIAS = {
    "area_alta": {
        "significa": "El área cubierta por filamentos supera el umbral de la regla. Con el valor por defecto, es "
                     "más área que en el 95 % de las imágenes de entrenamiento.",
        "accion": "Revisar la detección y dejar la región en seguimiento",
        "justificacion": "Mucha área filamentaria no es un peligro por sí misma: indica que hay más filamentos que "
                         "vigilar. Lo que importa es si alguno desaparece de golpe, y eso solo se ve analizando "
                         "las observaciones siguientes.",
        "pasos": [
            "Abrir la superposición y descartar manchas solares, bordes del disco o nubes marcados como filamentos.",
            "Si los filamentos son reales, analizar una observación GONG cada una o dos horas mientras sigan en el disco.",
            "Marcar la alerta como revisada.",
        ],
        "recursos": ["analista", "gong"],
        "escenarios": [
            {"nombre": "Actividad filamentaria alta real",
             "senales": "Los trazos marcados coinciden con estructuras oscuras y alargadas de la imagen y siguen "
                        "en la observación siguiente.",
             "que_hacer": "Seguimiento cada una o dos horas, sin escalar."},
            {"nombre": "Falsos positivos del modelo",
             "senales": "Manchas solares, el borde del disco o nubes aparecen marcados como filamentos.",
             "que_hacer": "Marcar la alerta como revisada y no escalar."},
        ],
        "impacto": "En minutos se sabe si hay más filamentos que vigilar y queda preparada la comparación con las "
                   "observaciones siguientes.",
        "riesgos": [
            "Si es un falso positivo y no se revisa, las alertas pierden credibilidad dentro del equipo.",
            "Si es real y no se sigue, la desaparición posterior de un filamento podría pasar sin revisar.",
        ],
        "nivel_actual": 1,
        "condicion": "Pasa al nivel 2 si en las observaciones siguientes un filamento extenso desaparece (alerta "
                     "prioritaria).",
    },
    "filamento_largo": {
        "significa": "Algún filamento supera el largo de la regla; con el valor por defecto, es más largo que el "
                     "95 % de los anotados. Los filamentos grandes son los que más se siguen, porque si "
                     "erupcionan pueden liberar una eyección de masa coronal.",
        "accion": "Confirmar el filamento y seguirlo cada una o dos horas",
        "justificacion": "Un filamento grande y estable no pide ninguna medida, pero es el candidato a erupcionar. "
                         "Seguirlo con observaciones cercanas es lo que permite detectar a tiempo su desaparición.",
        "pasos": [
            "Confirmar en la superposición que es un solo filamento y no dos unidos por el modelo.",
            "Analizar la siguiente observación GONG en una o dos horas: si el filamento se acorta a menos de la "
            "mitad, se activa la alerta de desaparición.",
            "Marcar la alerta como revisada.",
        ],
        "recursos": ["analista", "gong"],
        "escenarios": [
            {"nombre": "Filamento grande y estable",
             "senales": "Sigue con forma y largo parecidos en la observación siguiente.",
             "que_hacer": "Seguimiento mientras esté en el disco, sin escalar."},
            {"nombre": "Dos filamentos unidos por el modelo",
             "senales": "La superposición muestra un trazo con huecos o con un quiebre marcado.",
             "que_hacer": "Marcar la alerta como revisada y no escalar."},
        ],
        "impacto": "El filamento queda identificado y en seguimiento: si desaparece, la siguiente observación lo "
                   "muestra y se activa una alerta prioritaria.",
        "riesgos": [
            "Si no se programan observaciones cercanas, una erupción puede pasar sin alerta: la regla de "
            "desaparición necesita una observación anterior de menos de seis horas.",
        ],
        "nivel_actual": 1,
        "condicion": "Pasa al nivel 2 si el filamento desaparece entre dos observaciones cercanas (alerta "
                     "prioritaria).",
    },
    "desaparicion_filamento": {
        "significa": "Un filamento extenso dejó de verse entre dos observaciones cercanas: el más largo se acortó "
                     "más que el porcentaje de la regla. Es la señal típica de la erupción de un filamento, que "
                     "puede liberar una eyección de masa coronal; también puede deberse a la calidad de la imagen "
                     "o a que el modelo partió el filamento en trozos.",
        "accion": "Confirmar o descartar la erupción en la próxima hora",
        "justificacion": "Si fue una erupción, la eyección puede llegar a la Tierra en uno a cuatro días: "
                         "confirmarla pronto da tiempo para seguir los avisos oficiales. Filum no puede confirmarla "
                         "solo; la confirman SDO y SOHO LASCO.",
        "pasos": [
            "Comparar las dos imágenes en Filum: confirmar que el filamento ya no está y que no hay nubes.",
            "Analizar la misma hora en otra estación GONG para descartar un problema de la imagen.",
            "Revisar SDO/AIA (304 y 193 Å) entre las dos observaciones: material que se eleva y una zona oscura "
            "que queda en la corona.",
            "Revisar SOHO LASCO C2 y C3 en las horas siguientes: una eyección en forma de halo puede venir hacia "
            "la Tierra.",
            "Si hay una eyección hacia la Tierra, escalar al nivel 3 y seguir los avisos de NOAA SWPC o de la ESA.",
            "Registrar lo encontrado y marcar la alerta como revisada.",
        ],
        "recursos": ["analista", "gong", "sdo", "lasco", "responsable", "oficial"],
        "escenarios": [
            {"nombre": "Erupción con eyección",
             "senales": "El filamento ya no está en H-alfa, SDO muestra el material elevándose y LASCO registra "
                        "una eyección en las horas siguientes.",
             "que_hacer": "Escalar al nivel 3. Los operadores actúan solo con el aviso oficial."},
            {"nombre": "Desaparición sin eyección",
             "senales": "El filamento deja de verse, pero LASCO no registra ninguna eyección; a veces vuelve a "
                        "formarse en el mismo lugar en horas o días.",
             "que_hacer": "Mantenerlo en seguimiento y cerrar la alerta sin escalar."},
            {"nombre": "Problema de la imagen o del modelo",
             "senales": "Nubes, menos nitidez o el filamento partido en trozos en la superposición; en otra "
                        "estación el filamento sigue completo.",
             "que_hacer": "Marcar la alerta como revisada y no escalar."},
        ],
        "impacto": "La erupción se confirma o se descarta en la primera hora. Si salió una eyección hacia la "
                   "Tierra, el aviso oficial deja un margen de uno a cuatro días para que los operadores se "
                   "preparen.",
        "riesgos": [
            "Escalar un falso positivo moviliza a personas sin motivo: por eso se confirma con otro instrumento "
            "antes de pasar al nivel 3.",
            "No revisar a tiempo retrasa la confirmación de una eyección.",
            "Una alerta de Filum sola no justifica medidas operativas.",
        ],
        "nivel_actual": 2,
        "condicion": "Pasa al nivel 3 solo si SDO y LASCO confirman una erupción con eyección hacia la Tierra. "
                     "El nivel 4 actúa con el aviso oficial de tormenta geomagnética.",
    },
    "disminucion_area": {
        "significa": "El área de filamentos bajó mucho respecto de la observación anterior. Puede ser la erupción "
                     "de uno o más filamentos, pero también nubes o una imagen de peor calidad.",
        "accion": "Revisar en la próxima hora si la caída es real",
        "justificacion": "Una caída fuerte del área en pocas horas puede acompañar a una erupción. Antes de "
                         "escalar hay que descartar las causas comunes, que son nubes y cambios de calidad.",
        "pasos": [
            "Revisar si el mismo análisis tiene la alerta de calidad y mirar la imagen: descartar nubes.",
            "Analizar una imagen de la misma hora tomada por otra estación GONG.",
            "Si un filamento desapareció de verdad, buscar la erupción en SDO y una eyección en SOHO LASCO.",
            "Si hay una eyección hacia la Tierra, escalar al nivel 3 y seguir los avisos de NOAA SWPC o de la ESA.",
            "Registrar lo encontrado y marcar la alerta como revisada.",
        ],
        "recursos": ["analista", "gong", "sdo", "lasco", "responsable"],
        "escenarios": [
            {"nombre": "Erupción de uno o más filamentos",
             "senales": "En la comparación de las dos imágenes falta un filamento concreto; SDO muestra actividad "
                        "en esa zona.",
             "que_hacer": "Seguir los pasos de una erupción: confirmar en LASCO y escalar si hay eyección."},
            {"nombre": "Nubes o peor calidad",
             "senales": "La imagen nueva está más oscura o borrosa, o tiene la alerta de calidad.",
             "que_hacer": "Repetir con otra estación y cerrar si allí el área sigue igual."},
            {"nombre": "Diferencia entre estaciones",
             "senales": "Las dos observaciones son de estaciones distintas y el contraste cambia entre ellas.",
             "que_hacer": "Comparar con observaciones de la misma estación."},
        ],
        "impacto": "Se separa en la primera hora una posible erupción de un problema de la imagen.",
        "riesgos": [
            "Escalar sin descartar las nubes moviliza a personas sin motivo.",
            "Ignorar la caída puede retrasar la confirmación de una erupción.",
        ],
        "nivel_actual": 2,
        "condicion": "Pasa al nivel 3 solo si SDO y LASCO confirman una erupción con eyección hacia la Tierra.",
    },
    "calidad_baja": {
        "significa": "No se ve el disco solar completo o hay muchos píxeles saturados: el resultado del modelo es "
                     "poco confiable.",
        "accion": "Descartar este análisis y analizar otra observación",
        "justificacion": "Con una imagen defectuosa, cualquier área o largo medido puede ser falso; decidir con "
                         "ella llevaría a errores.",
        "pasos": [
            "No usar este análisis para decidir nada.",
            "Buscar una observación cercana en el tiempo, de otra estación GONG, y analizarla.",
            "Marcar la alerta como revisada.",
        ],
        "recursos": ["analista", "gong"],
        "escenarios": [
            {"nombre": "Nubes o disco incompleto", "senales": "Falta una parte del disco o se ve cortado.",
             "que_hacer": "Usar otra estación u otra hora."},
            {"nombre": "Imagen saturada", "senales": "Zonas blancas sin detalle.",
             "que_hacer": "Usar otra estación u otra hora."},
        ],
        "impacto": "Se evita decidir con datos defectuosos.",
        "riesgos": [
            "Si se usa este análisis, sus otras alertas pueden ser falsas.",
            "Mientras no haya otra observación, queda un hueco en el seguimiento.",
        ],
        "nivel_actual": 1,
        "condicion": "No se escala: el análisis no es confiable.",
    },
    "presencia": {
        "significa": "Solo registra que la imagen tiene filamentos; casi todas los tienen.",
        "accion": "No requiere acción",
        "justificacion": "Es una regla de registro, desactivada por defecto.",
        "pasos": ["No requiere acción."],
        "recursos": [],
        "escenarios": [],
        "impacto": "Deja constancia en el historial.",
        "riesgos": [],
        "nivel_actual": 1,
        "condicion": "No se escala.",
    },
}

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def _num(valor, decimales):
    """Número con coma decimal: _num(0.796, 2) da '0,80'."""
    return f"{valor:.{decimales}f}".replace(".", ",")


def _fecha(texto):
    """'2013-09-29 21:30:54' da '29 sep 2013, 21:30 UTC'."""
    if not texto:
        return "sin fecha"
    d = datetime.strptime(texto[:19], "%Y-%m-%d %H:%M:%S")
    return f"{d.day} {MESES[d.month - 1]} {d.year}, {d.hour:02d}:{d.minute:02d} UTC"


def _observacion(analisis):
    sitio = analisis.get("sitio")
    if sitio:
        return f"{_fecha(analisis.get('fecha_obs'))}, {sitio}"
    return _fecha(analisis.get("fecha_obs"))


def _sobre_umbral(alerta):
    """Cuánto supera el valor al umbral, en porcentaje del umbral."""
    if not alerta["umbral"]:
        return "sobre el umbral"
    exceso = 100 * (alerta["valor"] - alerta["umbral"]) / alerta["umbral"]
    return f"{_num(exceso, 0)} % por encima del umbral"


def _calidad_minima():
    for regla in reglas_vigentes():
        if regla["id"] == "calidad_baja":
            return regla["valor"]
    return 0.8


def _calidad_insuficiente(analisis):
    cal = analisis.get("calidad") or {}
    return cal.get("radio_disco_rel", 1.0) < _calidad_minima() or cal.get("saturados_pct", 0.0) > SATURADOS_MAX_PCT


def _confianza(analisis, anterior):
    """Confianza en la evidencia: baja si alguna imagen tiene mala calidad; media en los demás casos."""
    nivel = "media"
    motivos = ["La detección es automática y falta confirmarla con otro instrumento."]
    if _calidad_insuficiente(analisis):
        nivel = "baja"
        motivos.append("La calidad de esta imagen es insuficiente.")
    if anterior is not None:
        if _calidad_insuficiente(anterior):
            nivel = "baja"
            motivos.append("La calidad de la imagen anterior es insuficiente.")
        if anterior.get("sitio") != analisis.get("sitio"):
            motivos.append("Las dos observaciones son de estaciones distintas: el contraste puede cambiar entre sitios.")
    return {"nivel": nivel, "motivos": motivos}


def _evidencia(alerta, analisis, anterior, metricas_modelo):
    """Datos que sostienen la recomendación, cada uno con su fuente."""
    filas = []
    origen = f"Análisis #{analisis['id']}"
    filas.append({"dato": "Observación", "valor": _observacion(analisis),
                  "fuente": analisis.get("procedencia") or analisis.get("fuente")})
    regla = alerta["regla"]
    if regla == "area_alta":
        filas.append({"dato": "Área detectada",
                      "valor": f"{_num(analisis['area_pct_disco'], 2)} % del disco, {analisis['n_filamentos']} filamentos",
                      "fuente": origen})
        filas.append({"dato": "Umbral de la regla", "valor": f"{_num(alerta['umbral'], 2)} % ({_sobre_umbral(alerta)})",
                      "fuente": "Regla vigente"})
    elif regla == "filamento_largo":
        filas.append({"dato": "Filamento más largo",
                      "valor": f"{_num(analisis['largo_max_mm'] or 0, 0)} Mm, medida aproximada sobre el disco",
                      "fuente": origen})
        filas.append({"dato": "Umbral de la regla", "valor": f"{_num(alerta['umbral'], 0)} Mm ({_sobre_umbral(alerta)})",
                      "fuente": "Regla vigente"})
    elif regla in ("desaparicion_filamento", "disminucion_area") and anterior is not None:
        # Primero las dos observaciones comparadas y cuánto las separa; después las medidas de cada una
        fuente_antes = f"Análisis #{anterior['id']}"
        filas.append({"dato": "Observación anterior", "valor": _observacion(anterior), "fuente": fuente_antes})
        if anterior.get("fecha_obs") and analisis.get("fecha_obs"):
            filas.append({"dato": "Tiempo entre observaciones",
                          "valor": tiempo_entre(anterior["fecha_obs"], analisis["fecha_obs"]),
                          "fuente": "Fechas de observación"})
        if anterior.get("sitio") == analisis.get("sitio"):
            estaciones = f"La misma: {analisis.get('sitio') or 'sin dato'}"
        else:
            estaciones = f"Distintas: {anterior.get('sitio') or 'sin dato'} y {analisis.get('sitio') or 'sin dato'}"
        filas.append({"dato": "Estaciones", "valor": estaciones, "fuente": "Red GONG"})
        if regla == "desaparicion_filamento":
            filas.append({"dato": "Filamento más largo antes", "valor": f"{_num(anterior['largo_max_mm'] or 0, 0)} Mm",
                          "fuente": fuente_antes})
            filas.append({"dato": "Filamento más largo ahora", "valor": f"{_num(analisis['largo_max_mm'] or 0, 0)} Mm",
                          "fuente": origen})
            filas.append({"dato": "Acortamiento",
                          "valor": f"{_num(alerta['valor'], 0)} % (umbral {_num(alerta['umbral'], 0)} %)",
                          "fuente": "Regla vigente"})
        filas.append({"dato": "Área antes", "valor": f"{_num(anterior['area_pct_disco'], 2)} % del disco",
                      "fuente": fuente_antes})
        filas.append({"dato": "Área ahora", "valor": f"{_num(analisis['area_pct_disco'], 2)} % del disco",
                      "fuente": origen})
        if regla == "disminucion_area":
            filas.append({"dato": "Disminución",
                          "valor": f"{_num(alerta['valor'], 0)} % (umbral {_num(alerta['umbral'], 0)} %)",
                          "fuente": "Regla vigente"})
    elif regla == "calidad_baja":
        cal = analisis.get("calidad") or {}
        filas.append({"dato": "Radio relativo del disco",
                      "valor": f"{_num(cal.get('radio_disco_rel', 0), 3)} (mínimo {_num(_calidad_minima(), 2)})",
                      "fuente": origen})
        filas.append({"dato": "Píxeles saturados",
                      "valor": f"{_num(cal.get('saturados_pct', 0), 1)} % (máximo {SATURADOS_MAX_PCT} %)",
                      "fuente": origen})

    if regla != "calidad_baja":
        cal = analisis.get("calidad") or {}
        estado = "insuficiente" if _calidad_insuficiente(analisis) else "suficiente"
        filas.append({"dato": "Calidad de la imagen",
                      "valor": f"{estado}: radio relativo del disco {_num(cal.get('radio_disco_rel', 0), 3)}, "
                               f"{_num(cal.get('saturados_pct', 0), 1)} % de píxeles saturados",
                      "fuente": origen})
    otras = []
    for a in analisis.get("alertas", []):
        if a["id"] != alerta["id"]:
            otras.append(a["titulo"])
    if otras:
        filas.append({"dato": "Otras alertas del mismo análisis", "valor": ", ".join(otras), "fuente": origen})
    modelo = (metricas_modelo or {}).get("unet")
    if analisis.get("metodo") == "unet" and modelo:
        filas.append({"dato": "Desempeño del modelo",
                      "valor": f"PQ {_num(modelo['pq'], 3)} y F1 {_num(modelo['f1'], 3)} en "
                               f"{metricas_modelo.get('n_imagenes')} imágenes de prueba",
                      "fuente": "Evaluación del notebook 02"})
    if analisis.get("metricas_ref"):
        filas.append({"dato": "Coincidencia con la anotación de esta imagen",
                      "valor": f"Dice {_num(analisis['metricas_ref']['dice'], 3)}",
                      "fuente": "Máscara de referencia de MAGFiLO"})
    return filas


def resumen(alerta):
    """Lo mínimo para listar una alerta: acción, prioridad, plazo y quién actúa."""
    guia = GUIAS[alerta["regla"]]
    prioridad = PRIORIDAD.get(alerta["nivel"], PRIORIDAD["informativa"])
    return {"accion": guia["accion"], "prioridad": prioridad["codigo"], "plazo": prioridad["plazo"],
            "nivel_escalamiento": guia["nivel_actual"], "quien": ESCALAMIENTO[guia["nivel_actual"] - 1]["quien"]}


def guia_regla(regla_id):
    """Parte fija de la guía de una regla, para la pestaña Reglas."""
    guia = GUIAS[regla_id]
    return {"significa": guia["significa"], "accion": guia["accion"], "pasos": guia["pasos"]}


def recomendar(alerta_id, metricas_modelo=None):
    """Ficha de decisión completa de una alerta, o None si la alerta no existe."""
    alerta = almacen.obtener_alerta(alerta_id)
    if alerta is None:
        return None
    analisis = almacen.obtener_analisis(alerta["analisis_id"])
    anterior = None
    if alerta.get("anterior_id"):
        anterior = almacen.obtener_analisis(alerta["anterior_id"])   # None si ese análisis se borró
    guia = GUIAS[alerta["regla"]]
    prioridad = PRIORIDAD.get(alerta["nivel"], PRIORIDAD["informativa"])
    recursos = []
    for clave in guia["recursos"]:
        recursos.append(RECURSOS[clave])
    return {
        "alerta_id": alerta["id"],
        "analisis_id": alerta["analisis_id"],
        "anterior_id": anterior["id"] if anterior else None,
        "regla": alerta["regla"],
        "titulo": alerta["titulo"],
        "revisada": bool(alerta["revisada"]),
        "situacion": {"texto": alerta["detalle"], "observacion": _observacion(analisis)},
        "criticidad": {"nivel": alerta["nivel"], "confianza": _confianza(analisis, anterior)},
        "significa": guia["significa"],
        "accion": {"titulo": guia["accion"], "justificacion": guia["justificacion"], "pasos": guia["pasos"]},
        "recursos": recursos,
        "impacto": guia["impacto"],
        "riesgos": guia["riesgos"],
        "prioridad": prioridad,
        "escalamiento": {"nivel_actual": guia["nivel_actual"], "condicion": guia["condicion"],
                         "niveles": ESCALAMIENTO},
        "escenarios": guia["escenarios"],
        "evidencia": _evidencia(alerta, analisis, anterior, metricas_modelo),
        "limites": "Filum detecta y sigue filamentos; no predice erupciones ni su impacto. Esta ficha ordena la "
                   "revisión: las decisiones las toman personas, con los instrumentos y los avisos oficiales que "
                   "se indican.",
    }


ORDEN_NIVEL = {"prioritaria": 0, "atencion": 1, "informativa": 2}


def situacion():
    """Estado para el panel: alertas pendientes por nivel y la que conviene atender primero."""
    pendientes = almacen.listar_alertas(solo_pendientes=True, limite=1000)
    por_nivel = {"prioritaria": 0, "atencion": 0, "informativa": 0}
    for a in pendientes:
        por_nivel[a["nivel"]] = por_nivel.get(a["nivel"], 0) + 1
    if not pendientes:
        return {"estado": "normal", "por_nivel": por_nivel, "principal": None}
    # La principal: la de nivel más alto; entre iguales, la más reciente (la lista viene de la más nueva a la más vieja)
    principal = pendientes[0]
    for a in pendientes:
        if ORDEN_NIVEL.get(a["nivel"], 3) < ORDEN_NIVEL.get(principal["nivel"], 3):
            principal = a
    estado = "urgente" if por_nivel["prioritaria"] > 0 else "vigilancia"
    datos = {"alerta_id": principal["id"], "analisis_id": principal["analisis_id"], "titulo": principal["titulo"],
             "nivel": principal["nivel"], "detalle": principal["detalle"],
             "observacion": _observacion(principal)}
    datos.update(resumen(principal))
    return {"estado": estado, "por_nivel": por_nivel, "principal": datos}

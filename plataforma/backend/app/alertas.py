"""Reglas de alerta configurables, basadas en criterios que se pueden verificar.

Una alerta no es una predicción. El modelo detecta filamentos en una imagen;
no fue entrenado ni validado para anticipar erupciones o eyecciones de masa
coronal. Las reglas marcan situaciones que conviene que un especialista
revise: mucha área filamentaria, un filamento muy largo, una disminución
marcada del área o la desaparición de un filamento extenso entre observaciones
cercanas (seguimiento), o una imagen de mala calidad.

Los valores por defecto salen de las 537 imágenes de entrenamiento, medidas
con las mismas funciones que usa la plataforma (scripts/umbrales_alertas.py):
el percentil 95 del área filamentaria es 1,47 % del disco y el del largo de los
filamentos anotados es 348 px a 2048 px, unos 267 Mm. Se usan redondeados:
1,5 % y 270 Mm.
"""

from datetime import datetime

from . import almacen

REGLAS = {
    "area_alta": {
        "nombre": "Área filamentaria alta",
        "tipo": "deteccion",
        "descripcion": "Se activa cuando el área detectada supera el porcentaje indicado del disco solar. "
                       "El valor por defecto es el percentil 95 de las anotaciones de entrenamiento.",
        "unidad": "% del disco",
        "valor": 1.5,
        "extra": None,
        "activa": True,
        "nivel": "atencion",
    },
    "filamento_largo": {
        "nombre": "Filamento extenso",
        "tipo": "deteccion",
        "descripcion": "Se activa cuando algún filamento supera el largo indicado. Los filamentos grandes "
                       "son los que suelen seguirse en los reportes de clima espacial. Por defecto, percentil 95 "
                       "de los filamentos anotados.",
        "unidad": "Mm",
        "valor": 270.0,
        "extra": None,
        "activa": True,
        "nivel": "atencion",
    },
    "disminucion_area": {
        "nombre": "Disminución del área entre observaciones",
        "tipo": "seguimiento",
        "descripcion": "Compara con el análisis anterior más cercano (mismo método) dentro de la ventana de "
                       "horas indicada. Se activa si el área bajó al menos el porcentaje indicado. Una "
                       "desaparición rápida de un filamento puede acompañar a una erupción, pero también se "
                       "debe a nubes o a la calidad de la imagen: requiere revisión humana.",
        "unidad": "% de disminución",
        "valor": 50.0,
        "extra": 6.0,
        "extra_unidad": "horas",
        "activa": True,
        "nivel": "prioritaria",
    },
    # Agregada el 11/12 a partir de un caso real: en la erupción del 29/09/2013 (21:12 UTC), entre las
    # observaciones GONG de Big Bear de las 20:30 y las 21:30 el filamento más largo pasó de 417 a 177 Mm,
    # pero el área total bajó 47 % y la regla anterior (50 %) no se activó.
    "desaparicion_filamento": {
        "nombre": "Desaparición de un filamento extenso",
        "tipo": "seguimiento",
        "descripcion": "Compara con el análisis anterior más cercano (mismo método) dentro de la ventana de "
                       "horas indicada. Se activa si en esa observación había un filamento al menos tan largo "
                       "como el umbral de la regla Filamento extenso y ahora el más largo se acortó al menos el "
                       "porcentaje indicado. Es la señal directa de una posible erupción; también puede deberse "
                       "a la calidad de la imagen o a que el modelo partió el filamento: requiere revisión humana.",
        "unidad": "% de acortamiento",
        "valor": 50.0,
        "extra": 6.0,
        "extra_unidad": "horas",
        "activa": True,
        "nivel": "prioritaria",
    },
    "calidad_baja": {
        "nombre": "Calidad de imagen insuficiente",
        "tipo": "calidad",
        "descripcion": "Se activa si no se encuentra un disco solar completo (radio menor al indicado, como "
                       "fracción del máximo) o si más del 5 % de los píxeles está saturado. En esos casos el "
                       "resultado del modelo es poco confiable.",
        "unidad": "radio relativo mínimo",
        "valor": 0.8,
        "extra": None,
        "activa": True,
        "nivel": "atencion",
    },
    "presencia": {
        "nombre": "Presencia de filamentos",
        "tipo": "deteccion",
        "descripcion": "Registra cada análisis con al menos el número indicado de filamentos. Está desactivada "
                       "por defecto porque casi todas las imágenes del Sol tienen filamentos.",
        "unidad": "filamentos",
        "valor": 1.0,
        "extra": None,
        "activa": False,
        "nivel": "informativa",
    },
}


def reglas_vigentes():
    """Reglas con los valores guardados por el usuario, o los de por defecto."""
    guardadas = almacen.leer_reglas_guardadas()
    vigentes = []
    for regla_id, base in REGLAS.items():
        regla = dict(base)
        regla["id"] = regla_id
        regla["valor_defecto"] = base["valor"]
        if regla_id in guardadas:
            regla["activa"] = bool(guardadas[regla_id]["activa"])
            regla["valor"] = guardadas[regla_id]["valor"]
            if guardadas[regla_id]["extra"] is not None:
                regla["extra"] = guardadas[regla_id]["extra"]
        vigentes.append(regla)
    return vigentes


# Porcentaje de píxeles saturados (valor 250 o más) a partir del cual la imagen se considera dudosa
SATURADOS_MAX_PCT = 5


def evaluar(analisis_id, meta, resultado):
    """Aplica las reglas activas a un análisis recién guardado y devuelve las alertas generadas."""
    ind = resultado["indicadores"]
    calidad = resultado["calidad"]
    alertas = []
    vigentes = reglas_vigentes()
    # Largo que define un "filamento extenso": el de la regla Filamento extenso, aunque esté desactivada
    largo_extenso = REGLAS["filamento_largo"]["valor"]
    for regla in vigentes:
        if regla["id"] == "filamento_largo":
            largo_extenso = regla["valor"]
    for regla in vigentes:
        if not regla["activa"]:
            continue
        rid = regla["id"]
        v = regla["valor"]
        if rid == "area_alta" and ind["area_pct_disco"] >= v:
            alertas.append(_alerta(regla, ind["area_pct_disco"],
                                   f"El área detectada es {_num(ind['area_pct_disco'], 2)} % del disco "
                                   f"(umbral {_num(v, 2)} %)."))
        elif rid == "filamento_largo" and ind["largo_max_mm"] and ind["largo_max_mm"] >= v:
            alertas.append(_alerta(regla, ind["largo_max_mm"],
                                   f"El filamento más largo mide unos {_num(ind['largo_max_mm'], 0)} Mm "
                                   f"(umbral {_num(v, 0)} Mm). Medida aproximada, proyectada sobre el disco."))
        elif rid == "disminucion_area":
            anterior = almacen.analisis_anterior(analisis_id, meta.get("fecha_obs"), regla["extra"])
            if anterior and anterior["area_pct_disco"] > 0.1:
                caida = 100 * (anterior["area_pct_disco"] - ind["area_pct_disco"]) / anterior["area_pct_disco"]
                if caida >= v:
                    alertas.append(_alerta(regla, caida,
                                           f"El área bajó {_num(caida, 0)} % respecto de "
                                           f"{_observacion_anterior(anterior, meta['fecha_obs'])}. Revisar si el "
                                           f"cambio es real o se debe a la calidad de alguna de las dos imágenes.",
                                           anterior["id"]))
        elif rid == "desaparicion_filamento":
            anterior = almacen.analisis_anterior(analisis_id, meta.get("fecha_obs"), regla["extra"])
            # Solo cuenta si en la observación anterior había un filamento extenso
            if anterior and anterior["largo_max_mm"] and anterior["largo_max_mm"] >= largo_extenso:
                largo_ahora = ind["largo_max_mm"] or 0.0
                acortamiento = 100 * (anterior["largo_max_mm"] - largo_ahora) / anterior["largo_max_mm"]
                if acortamiento >= v:
                    alertas.append(_alerta(regla, acortamiento,
                                           f"El filamento más largo medía unos {_num(anterior['largo_max_mm'], 0)} Mm "
                                           f"en {_observacion_anterior(anterior, meta['fecha_obs'])}, y ahora el más "
                                           f"largo mide {_num(largo_ahora, 0)} Mm: se acortó {_num(acortamiento, 0)} %. "
                                           f"Puede ser la erupción del filamento o un corte del modelo por la calidad "
                                           f"de la imagen.", anterior["id"]))
        elif rid == "calidad_baja":
            # Se informan solo las condiciones que fallaron, con sus valores
            motivos = []
            if calidad["radio_disco_rel"] < v:
                motivos.append(f"el radio relativo del disco es {_num(calidad['radio_disco_rel'], 3)} "
                               f"(mínimo {_num(v, 2)})")
            if calidad["saturados_pct"] > SATURADOS_MAX_PCT:
                motivos.append(f"el {_num(calidad['saturados_pct'], 1)} % de los píxeles de la imagen están "
                               f"saturados (máximo {SATURADOS_MAX_PCT} %)")
            if motivos:
                alertas.append(_alerta(regla, calidad["radio_disco_rel"],
                                       "En esta imagen " + " y ".join(motivos) + "."))
        elif rid == "presencia" and ind["n_filamentos"] >= v:
            alertas.append(_alerta(regla, ind["n_filamentos"],
                                   f"Se detectaron {ind['n_filamentos']} filamentos."))
    almacen.guardar_alertas(analisis_id, alertas)
    return alertas


def _num(valor, decimales):
    """Número con coma decimal, como se escribe en español: _num(0.796, 2) da '0,80'."""
    return f"{valor:.{decimales}f}".replace(".", ",")


def tiempo_entre(fecha_antes, fecha_despues):
    """Tiempo entre dos fechas de observación, en palabras: '45 minutos', '1 hora', '2,5 horas'.

    Las fechas tienen la forma '2013-09-29 21:30:54'; strptime las convierte en fechas para poder restarlas.
    También la usa la ficha de decisión (recomendaciones.py).
    """
    antes = datetime.strptime(fecha_antes[:19], "%Y-%m-%d %H:%M:%S")
    despues = datetime.strptime(fecha_despues[:19], "%Y-%m-%d %H:%M:%S")
    minutos = round((despues - antes).total_seconds() / 60)
    if minutos == 1:
        return "1 minuto"
    if minutos < 60:
        return f"{minutos} minutos"
    horas = round(minutos / 60, 1)
    if horas == 1:
        return "1 hora"
    if horas == int(horas):
        return f"{int(horas)} horas"
    return f"{_num(horas, 1)} horas"


def _observacion_anterior(anterior, fecha_obs):
    """La observación con la que se comparó, en palabras: 'la observación anterior, 1 hora antes (análisis #1)'."""
    return f"la observación anterior, {tiempo_entre(anterior['fecha_obs'], fecha_obs)} antes (análisis #{anterior['id']})"


def _alerta(regla, valor, detalle, anterior_id=None):
    # anterior_id: análisis con el que se comparó (solo en las reglas de seguimiento), para la ficha de decisión
    return {"regla": regla["id"], "nivel": regla["nivel"], "titulo": regla["nombre"],
            "detalle": detalle, "valor": float(valor), "umbral": float(regla["valor"]), "anterior_id": anterior_id}

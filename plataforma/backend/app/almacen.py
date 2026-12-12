"""Persistencia: base SQLite con los análisis, filamentos, alertas, reglas y notificaciones.

SQLite viene con Python, no necesita un servidor aparte y guarda todo en un
solo archivo (almacen/filum.db). Para varios usuarios simultáneos en una
institución se puede cambiar por PostgreSQL sin tocar el resto del sistema,
porque todo el acceso a datos pasa por este módulo.

Las imágenes de cada análisis se guardan en almacen/analisis/<id>/.
"""

import json
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime

from . import config

ESQUEMA = """
CREATE TABLE IF NOT EXISTS analisis (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    creado          TEXT NOT NULL,
    fuente          TEXT NOT NULL,
    nombre          TEXT NOT NULL,
    nombre_original TEXT,
    fecha_obs       TEXT,
    sitio           TEXT,
    procedencia     TEXT,
    url             TEXT,
    metodo          TEXT NOT NULL,
    parametros      TEXT NOT NULL,
    modelo          TEXT,
    n_filamentos    INTEGER NOT NULL,
    area_total_px   INTEGER NOT NULL,
    area_pct_disco  REAL NOT NULL,
    largo_max_mm    REAL,
    puntuacion_media REAL,
    duracion_s      REAL,
    calidad         TEXT NOT NULL,
    indicadores     TEXT NOT NULL,
    metricas_ref    TEXT
);
CREATE TABLE IF NOT EXISTS filamentos (
    analisis_id INTEGER NOT NULL REFERENCES analisis(id) ON DELETE CASCADE,
    numero      INTEGER NOT NULL,
    area_px     INTEGER NOT NULL,
    largo_px    REAL,
    ancho_px    REAL,
    largo_mm    REAL,
    centro_x    REAL,
    centro_y    REAL,
    caja        TEXT,
    puntuacion  REAL
);
CREATE TABLE IF NOT EXISTS alertas (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    analisis_id INTEGER NOT NULL REFERENCES analisis(id) ON DELETE CASCADE,
    creado      TEXT NOT NULL,
    regla       TEXT NOT NULL,
    nivel       TEXT NOT NULL,
    titulo      TEXT NOT NULL,
    detalle     TEXT NOT NULL,
    valor       REAL,
    umbral      REAL,
    revisada    INTEGER NOT NULL DEFAULT 0,
    anterior_id INTEGER
);
CREATE TABLE IF NOT EXISTS reglas (
    id          TEXT PRIMARY KEY,
    activa      INTEGER NOT NULL,
    valor       REAL NOT NULL,
    extra       REAL
);
CREATE TABLE IF NOT EXISTS notificaciones (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    alerta_id    INTEGER NOT NULL REFERENCES alertas(id) ON DELETE CASCADE,
    creado       TEXT NOT NULL,
    canal        TEXT NOT NULL,
    destinatario TEXT NOT NULL,
    asunto       TEXT NOT NULL,
    mensaje      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_analisis_fecha ON analisis(fecha_obs);
CREATE INDEX IF NOT EXISTS idx_alertas_analisis ON alertas(analisis_id);
CREATE INDEX IF NOT EXISTS idx_notificaciones_alerta ON notificaciones(alerta_id);
"""


def ruta_bd():
    return config.DIR_ALMACEN / "filum.db"


@contextmanager
def conexion():
    """Abre una conexión por operación; SQLite lo resuelve en microsegundos."""
    con = sqlite3.connect(ruta_bd())
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()
    finally:
        con.close()


def iniciar():
    config.preparar_carpetas()
    with conexion() as con:
        con.executescript(ESQUEMA)
        # Las bases creadas antes del 11/12 no tienen la columna anterior_id en alertas.
        # CREATE TABLE IF NOT EXISTS no agrega columnas a una tabla que ya existe; ALTER TABLE sí.
        columnas = []
        for fila in con.execute("PRAGMA table_info(alertas)"):
            columnas.append(fila["name"])
        if "anterior_id" not in columnas:
            con.execute("ALTER TABLE alertas ADD COLUMN anterior_id INTEGER")


def ahora():
    return datetime.now().isoformat(timespec="seconds")


def carpeta_analisis(analisis_id):
    carpeta = config.DIR_ALMACEN / "analisis" / str(int(analisis_id))
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def guardar_analisis(meta, resultado, modelo, metricas_ref):
    ind = resultado["indicadores"]
    with conexion() as con:
        cursor = con.execute(
            """INSERT INTO analisis (creado, fuente, nombre, nombre_original, fecha_obs, sitio, procedencia, url,
                   metodo, parametros, modelo, n_filamentos, area_total_px, area_pct_disco, largo_max_mm,
                   puntuacion_media, duracion_s, calidad, indicadores, metricas_ref)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (ahora(), meta["fuente"], meta["nombre"], meta.get("nombre_original"), meta.get("fecha_obs"),
             meta.get("sitio"), meta.get("procedencia"), meta.get("url"), resultado["metodo"],
             json.dumps(resultado["parametros"]), modelo, ind["n_filamentos"], ind["area_total_px"],
             ind["area_pct_disco"], ind["largo_max_mm"], ind["puntuacion_media"], ind["duracion_s"],
             json.dumps(resultado["calidad"]), json.dumps(ind),
             None if metricas_ref is None else json.dumps(metricas_ref)))
        analisis_id = cursor.lastrowid
        for f in resultado["filamentos"]:
            con.execute(
                """INSERT INTO filamentos (analisis_id, numero, area_px, largo_px, ancho_px, largo_mm,
                       centro_x, centro_y, caja, puntuacion) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (analisis_id, f["id"], f["area_px"], f["largo_px"], f["ancho_px"], f["largo_mm"],
                 f["centro_x"], f["centro_y"], json.dumps(f["caja"]), f["puntuacion"]))
    return analisis_id


def _fila_a_dict(fila):
    d = dict(fila)
    for clave in ("parametros", "calidad", "indicadores", "metricas_ref"):
        if d.get(clave):
            d[clave] = json.loads(d[clave])
    return d


def obtener_analisis(analisis_id):
    with conexion() as con:
        fila = con.execute("SELECT * FROM analisis WHERE id = ?", (analisis_id,)).fetchone()
        if fila is None:
            return None
        datos = _fila_a_dict(fila)
        filamentos = con.execute(
            "SELECT * FROM filamentos WHERE analisis_id = ? ORDER BY area_px DESC", (analisis_id,)).fetchall()
        datos["filamentos"] = []
        for f in filamentos:
            item = dict(f)
            item["caja"] = json.loads(item["caja"]) if item["caja"] else None
            datos["filamentos"].append(item)
        alertas = con.execute("SELECT * FROM alertas WHERE analisis_id = ? ORDER BY id", (analisis_id,)).fetchall()
        datos["alertas"] = [dict(a) for a in alertas]
    return datos


def listar_analisis(limite=50, desplazamiento=0, fuente=None, metodo=None):
    condiciones = []
    valores = []
    if fuente:
        condiciones.append("fuente = ?")
        valores.append(fuente)
    if metodo:
        condiciones.append("metodo = ?")
        valores.append(metodo)
    where = ("WHERE " + " AND ".join(condiciones)) if condiciones else ""
    with conexion() as con:
        total = con.execute(f"SELECT COUNT(*) FROM analisis {where}", valores).fetchone()[0]
        filas = con.execute(
            f"""SELECT a.*, (SELECT COUNT(*) FROM alertas l WHERE l.analisis_id = a.id) AS n_alertas
                FROM analisis a {where} ORDER BY a.id DESC LIMIT ? OFFSET ?""",
            valores + [int(limite), int(desplazamiento)]).fetchall()
    return total, [_fila_a_dict(f) for f in filas]


def eliminar_analisis(analisis_id):
    with conexion() as con:
        borradas = con.execute("DELETE FROM analisis WHERE id = ?", (analisis_id,)).rowcount
    carpeta = config.DIR_ALMACEN / "analisis" / str(int(analisis_id))
    if carpeta.exists():
        shutil.rmtree(carpeta)
    return borradas > 0


def analisis_anterior(analisis_id, fecha_obs, horas):
    """Análisis más reciente con fecha de observación anterior, dentro de la ventana dada.

    Solo se comparan análisis hechos con el mismo método. Las seis estaciones
    GONG observan el mismo Sol, así que sirven observaciones de distintos sitios.
    """
    if not fecha_obs:
        return None
    with conexion() as con:
        actual = con.execute("SELECT metodo FROM analisis WHERE id = ?", (analisis_id,)).fetchone()
        fila = con.execute(
            """SELECT * FROM analisis
               WHERE id != ? AND metodo = ? AND fecha_obs IS NOT NULL AND fecha_obs < ?
                 AND (julianday(?) - julianday(fecha_obs)) * 24 <= ?
               ORDER BY fecha_obs DESC LIMIT 1""",
            (analisis_id, actual["metodo"], fecha_obs, fecha_obs, horas)).fetchone()
    return None if fila is None else _fila_a_dict(fila)


# Alertas y reglas -----------------------------------------------------------------

def guardar_alertas(analisis_id, alertas):
    with conexion() as con:
        for a in alertas:
            con.execute(
                """INSERT INTO alertas (analisis_id, creado, regla, nivel, titulo, detalle, valor, umbral, anterior_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (analisis_id, ahora(), a["regla"], a["nivel"], a["titulo"], a["detalle"], a["valor"], a["umbral"],
                 a.get("anterior_id")))


def obtener_alerta(alerta_id):
    """Una alerta con los datos básicos de su análisis, o None si no existe."""
    with conexion() as con:
        fila = con.execute(
            """SELECT l.*, a.nombre, a.fuente, a.fecha_obs, a.sitio FROM alertas l
               JOIN analisis a ON a.id = l.analisis_id WHERE l.id = ?""", (int(alerta_id),)).fetchone()
    return None if fila is None else dict(fila)


def listar_alertas(solo_pendientes=False, limite=100):
    where = "WHERE l.revisada = 0" if solo_pendientes else ""
    with conexion() as con:
        filas = con.execute(
            f"""SELECT l.*, a.nombre, a.fuente, a.fecha_obs, a.sitio FROM alertas l
                JOIN analisis a ON a.id = l.analisis_id {where}
                ORDER BY l.id DESC LIMIT ?""", (int(limite),)).fetchall()
    return [dict(f) for f in filas]


def marcar_alerta(alerta_id, revisada):
    with conexion() as con:
        cambiadas = con.execute("UPDATE alertas SET revisada = ? WHERE id = ?",
                                (1 if revisada else 0, alerta_id)).rowcount
    return cambiadas > 0


# Notificaciones (simuladas) ---------------------------------------------------------
# Filum no envía correos ni mensajes: registra lo que se habría enviado. En una instalación
# real, aquí se conectaría un servidor de correo o un servicio de mensajería.

def guardar_notificacion(alerta_id, canal, destinatario, asunto, mensaje):
    """Registra una notificación de una alerta. Devuelve None si la alerta no existe."""
    with conexion() as con:
        if con.execute("SELECT 1 FROM alertas WHERE id = ?", (alerta_id,)).fetchone() is None:
            return None
        cursor = con.execute(
            """INSERT INTO notificaciones (alerta_id, creado, canal, destinatario, asunto, mensaje)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (alerta_id, ahora(), canal, destinatario, asunto, mensaje))
        fila = con.execute("SELECT * FROM notificaciones WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return dict(fila)


def listar_notificaciones(limite=200):
    with conexion() as con:
        filas = con.execute(
            """SELECT n.*, l.titulo, l.nivel, l.analisis_id FROM notificaciones n
               JOIN alertas l ON l.id = n.alerta_id
               ORDER BY n.id DESC LIMIT ?""", (int(limite),)).fetchall()
    return [dict(f) for f in filas]


def leer_reglas_guardadas():
    with conexion() as con:
        filas = con.execute("SELECT * FROM reglas").fetchall()
    return {f["id"]: dict(f) for f in filas}


def guardar_regla(regla_id, activa, valor, extra):
    with conexion() as con:
        con.execute(
            """INSERT INTO reglas (id, activa, valor, extra) VALUES (?, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET activa = excluded.activa, valor = excluded.valor,
               extra = excluded.extra""",
            (regla_id, 1 if activa else 0, float(valor), None if extra is None else float(extra)))


# Resumen para el panel ------------------------------------------------------------

def resumen():
    with conexion() as con:
        total = con.execute("SELECT COUNT(*) FROM analisis").fetchone()[0]
        filamentos = con.execute("SELECT COALESCE(SUM(n_filamentos), 0) FROM analisis").fetchone()[0]
        pendientes = con.execute("SELECT COUNT(*) FROM alertas WHERE revisada = 0").fetchone()[0]
        por_fuente = [dict(f) for f in con.execute(
            "SELECT fuente, COUNT(*) AS cantidad FROM analisis GROUP BY fuente ORDER BY cantidad DESC")]
        por_metodo = [dict(f) for f in con.execute(
            "SELECT metodo, COUNT(*) AS cantidad FROM analisis GROUP BY metodo")]
        serie = [dict(f) for f in con.execute(
            """SELECT id, fecha_obs, sitio, fuente, n_filamentos, area_pct_disco FROM analisis
               WHERE fecha_obs IS NOT NULL AND metodo = 'unet' ORDER BY fecha_obs""")]
        ultima = con.execute("SELECT MAX(fecha_obs) FROM analisis").fetchone()[0]
        con_ref = con.execute(
            "SELECT metricas_ref FROM analisis WHERE metricas_ref IS NOT NULL AND metodo = 'unet'").fetchall()
    return {"total_analisis": total, "total_filamentos": filamentos, "alertas_pendientes": pendientes,
            "por_fuente": por_fuente, "por_metodo": por_metodo, "serie": serie,
            "ultima_observacion": ultima, "analisis_con_referencia": len(con_ref)}

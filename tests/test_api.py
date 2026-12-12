"""Pruebas de la API de la plataforma con el modelo y los datos reales del repositorio.

Usan un almacén temporal (ver conftest.py), así que no modifican el historial real.
"""

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import alertas, almacen, config
from app.fuentes import catalogo
from app.main import app


@pytest.fixture(scope="module")
def cliente():
    with TestClient(app) as c:
        yield c


def png(lado, valor=120):
    img = np.full((lado, lado), 8, np.uint8)
    cv2.circle(img, (lado // 2, lado // 2), int(lado * 0.45), valor, -1)
    return cv2.imencode(".png", img)[1].tobytes()


def test_salud(cliente):
    r = cliente.get("/api/salud")
    assert r.status_code == 200
    datos = r.json()
    assert datos["modelo_cargado"] is True
    assert datos["base_de_datos"] is True


def test_fuentes_y_listados(cliente):
    fuentes = {f["id"]: f for f in cliente.get("/api/fuentes").json()}
    assert set(fuentes) == {"referencia", "demostracion", "gong", "subida"}
    assert fuentes["referencia"]["con_referencia"] is True
    assert len(cliente.get("/api/fuentes/referencia/imagenes").json()["imagenes"]) == 100
    assert len(cliente.get("/api/fuentes/demostracion/imagenes").json()["imagenes"]) == 180


def test_listado_gong_sin_conexion(cliente, monkeypatch):
    html = '<a href="20261207010442Lh.jpg">x</a><a href="20261207010542Lh.jpg">y</a><a href="otra.jpg">z</a>'
    monkeypatch.setattr(catalogo, "_descargar", lambda url: html.encode())
    catalogo._listados_gong.clear()
    r = cliente.get("/api/fuentes/gong/imagenes?fecha=2026-12-07")
    assert r.status_code == 200
    imagenes = r.json()["imagenes"]
    assert [i["nombre"] for i in imagenes] == ["20261207010542Lh.jpg", "20261207010442Lh.jpg"]
    assert imagenes[0]["sitio"] == "Learmonth (Australia)"


def test_gong_caido_responde_503(cliente, monkeypatch):
    def falla(url):
        raise OSError("sin red")
    monkeypatch.setattr(catalogo, "_descargar", falla)
    catalogo._listados_gong.clear()
    r = cliente.get("/api/fuentes/gong/imagenes?fecha=2026-12-06")
    assert r.status_code == 503
    assert "GONG" in r.json()["detalle"]


def test_subida_valida_formato_y_tamano(cliente):
    r = cliente.post("/api/subidas", content=b"no es una imagen", headers={"X-Nombre-Archivo": "x.txt"})
    assert r.status_code == 422
    assert "Formato" in r.json()["detalle"]
    r = cliente.post("/api/subidas", content=png(200), headers={"X-Nombre-Archivo": "chica.png"})
    assert r.status_code == 422
    assert "mínimo" in r.json()["detalle"]
    r = cliente.post("/api/subidas", content=png(600), headers={"X-Nombre-Archivo": "20140609195854Bh.png"})
    assert r.status_code == 201
    meta = r.json()
    assert meta["sitio"] == "Big Bear (EE. UU.)"
    assert any(i["nombre"] == meta["nombre"] for i in cliente.get("/api/fuentes/subida/imagenes").json()["imagenes"])


def test_nombre_con_ruta_es_rechazado(cliente):
    r = cliente.post("/api/analisis", json={"fuente": "demostracion", "nombre": "../../secreto.jpg"})
    assert r.status_code == 400


def test_parametros_fuera_de_rango(cliente):
    r = cliente.post("/api/analisis", json={"fuente": "demostracion", "nombre": "abcde.jpg", "umbral": 3})
    assert r.status_code == 422


def test_analisis_con_referencia_reporte_y_borrado(cliente):
    nombre = cliente.get("/api/fuentes/referencia/imagenes").json()["imagenes"][0]["nombre"]
    r = cliente.post("/api/analisis", json={"fuente": "referencia", "nombre": nombre})
    assert r.status_code == 201, r.text
    a = r.json()
    assert a["metodo"] == "unet"
    for clave in ("dice", "iou", "precision", "recall", "f1", "pq", "tp", "fp", "fn"):
        assert clave in a["metricas_ref"]
    assert a["n_filamentos"] == len(a["filamentos"])
    for archivo in ("original.jpg", "probabilidad.png", "mascara.png", "superposicion.png", "referencia.png"):
        assert cliente.get(f"/api/analisis/{a['id']}/archivos/{archivo}").status_code == 200
    reporte = cliente.get(f"/api/analisis/{a['id']}/reporte")
    assert reporte.status_code == 200 and "Comparación con la anotación" in reporte.text
    assert cliente.get(f"/api/analisis/{a['id']}/filamentos.csv").text.startswith("numero,")
    assert cliente.get("/api/analisis").json()["total"] >= 1
    assert cliente.delete(f"/api/analisis/{a['id']}").status_code == 204
    assert cliente.get(f"/api/analisis/{a['id']}").status_code == 404


def test_metodo_clasico_sin_referencia(cliente):
    nombre = cliente.get("/api/fuentes/demostracion/imagenes").json()["imagenes"][0]["nombre"]
    r = cliente.post("/api/analisis", json={"fuente": "demostracion", "nombre": nombre, "metodo": "clasico"})
    assert r.status_code == 201
    a = r.json()
    assert a["metricas_ref"] is None
    assert a["parametros"]["umbral_rel"] == pytest.approx(0.92)


def test_reglas_configurables_generan_alertas(cliente):
    assert cliente.put("/api/reglas/no_existe", json={"activa": True, "valor": 1}).status_code == 404
    assert cliente.put("/api/reglas/area_alta", json={"activa": True, "valor": -1}).status_code == 422
    r = cliente.put("/api/reglas/area_alta", json={"activa": True, "valor": 0})
    assert r.status_code == 200 and r.json()["valor"] == 0
    nombre = cliente.get("/api/fuentes/demostracion/imagenes").json()["imagenes"][1]["nombre"]
    a = cliente.post("/api/analisis", json={"fuente": "demostracion", "nombre": nombre, "metodo": "clasico"}).json()
    reglas_disparadas = [al["regla"] for al in a["alertas"]]
    assert "area_alta" in reglas_disparadas
    pendientes = cliente.get("/api/alertas?pendientes=true").json()
    alerta = next(al for al in pendientes if al["analisis_id"] == a["id"])
    assert cliente.patch(f"/api/alertas/{alerta['id']}", json={"revisada": True}).status_code == 200
    # Se restituye el valor por defecto para no afectar a otras pruebas
    cliente.put("/api/reglas/area_alta", json={"activa": True, "valor": alertas.REGLAS["area_alta"]["valor"]})


def test_resumen_del_panel(cliente):
    r = cliente.get("/api/resumen").json()
    for clave in ("total_analisis", "total_filamentos", "alertas_pendientes", "por_fuente", "serie", "ultimos",
                  "situacion"):
        assert clave in r
    assert r["situacion"]["estado"] in ("normal", "vigilancia", "urgente")
    assert str(config.DIR_ALMACEN) != ""


def resultado_de_prueba(area, largo):
    """Resultado de análisis armado a mano (sin imagen), con lo que usan las reglas y el almacén."""
    return {"metodo": "unet", "parametros": {}, "filamentos": [],
            "calidad": {"radio_disco_rel": 0.95, "saturados_pct": 0.1},
            "indicadores": {"n_filamentos": 3, "area_total_px": 1000, "area_pct_disco": area, "largo_max_mm": largo,
                            "puntuacion_media": 0.8, "duracion_s": 1.0}}


def test_desaparicion_de_filamento_y_ficha_de_decision(cliente):
    # Números del caso real del 29/09/2013 (Big Bear, 20:30 y 21:30 UTC), con una fecha que no choca con otras pruebas
    meta = {"fuente": "subida", "nombre": "prueba_antes.png", "fecha_obs": "2001-01-01 10:00:00",
            "sitio": "Big Bear (EE. UU.)", "procedencia": "Prueba"}
    antes = almacen.guardar_analisis(meta, resultado_de_prueba(1.6, 417.0), "U-Net", None)
    alertas.evaluar(antes, meta, resultado_de_prueba(1.6, 417.0))
    meta_despues = dict(meta, nombre="prueba_despues.png", fecha_obs="2001-01-01 11:00:00")
    despues = almacen.guardar_analisis(meta_despues, resultado_de_prueba(0.85, 177.0), "U-Net", None)
    generadas = [a["regla"] for a in alertas.evaluar(despues, meta_despues, resultado_de_prueba(0.85, 177.0))]
    assert "desaparicion_filamento" in generadas       # el largo bajó 58 %
    assert "disminucion_area" not in generadas         # el área bajó 47 %, menos que el 50 % de esa regla

    lista = cliente.get("/api/alertas").json()
    alerta = next(a for a in lista if a["analisis_id"] == despues and a["regla"] == "desaparicion_filamento")
    assert alerta["nivel"] == "prioritaria" and alerta["anterior_id"] == antes
    assert f"1 hora antes (análisis #{antes})" in alerta["detalle"]
    assert alerta["recomendacion"]["prioridad"] == "P1"

    ficha = cliente.get(f"/api/alertas/{alerta['id']}/recomendacion").json()
    for clave in ("situacion", "criticidad", "accion", "recursos", "impacto", "riesgos", "prioridad",
                  "escalamiento", "escenarios", "evidencia"):
        assert ficha[clave], clave
    datos = [e["dato"] for e in ficha["evidencia"]]
    assert "Filamento más largo antes" in datos and "Tiempo entre observaciones" in datos
    assert ficha["escalamiento"]["nivel_actual"] == 2
    assert cliente.get("/api/alertas/999999/recomendacion").status_code == 404
    # Situación del panel: con una prioritaria pendiente, el estado es urgente
    assert cliente.get("/api/resumen").json()["situacion"]["estado"] == "urgente"
    for a in lista:
        if a["analisis_id"] in (antes, despues):
            cliente.patch(f"/api/alertas/{a['id']}", json={"revisada": True})


def test_tiempo_entre_observaciones_en_palabras():
    assert alertas.tiempo_entre("2013-09-29 20:30:54", "2013-09-29 20:31:54") == "1 minuto"
    assert alertas.tiempo_entre("2013-09-29 20:30:54", "2013-09-29 21:15:54") == "45 minutos"
    assert alertas.tiempo_entre("2013-09-29 20:30:54", "2013-09-29 21:30:54") == "1 hora"
    assert alertas.tiempo_entre("2013-09-29 20:30:54", "2013-09-29 23:00:54") == "2,5 horas"
    assert alertas.tiempo_entre("2013-09-29 20:30:54", "2013-09-30 02:30:54") == "6 horas"


def test_cada_regla_tiene_su_guia(cliente):
    for regla in cliente.get("/api/reglas").json():
        assert regla["guia"]["accion"] and regla["guia"]["pasos"], regla["id"]


def test_notificaciones_simuladas(cliente):
    # Una alerta real: con el umbral de área en 0, cualquier análisis la genera
    cliente.put("/api/reglas/area_alta", json={"activa": True, "valor": 0})
    nombre = cliente.get("/api/fuentes/demostracion/imagenes").json()["imagenes"][0]["nombre"]
    a = cliente.post("/api/analisis", json={"fuente": "demostracion", "nombre": nombre, "metodo": "clasico"}).json()
    cliente.put("/api/reglas/area_alta", json={"activa": True, "valor": alertas.REGLAS["area_alta"]["valor"]})
    alerta = next(al for al in cliente.get("/api/alertas").json() if al["analisis_id"] == a["id"])

    datos = {"canal": "correo", "destinatario": "monitoreo.solar@example.org", "asunto": "Prueba", "mensaje": "Texto"}
    r = cliente.post(f"/api/alertas/{alerta['id']}/notificaciones", json=datos)
    assert r.status_code == 201
    assert r.json()["simulada"] is True
    assert cliente.get("/api/notificaciones").json()[0]["alerta_id"] == alerta["id"]

    # Canal desconocido y alerta inexistente
    datos_fax = dict(datos)
    datos_fax["canal"] = "fax"
    assert cliente.post(f"/api/alertas/{alerta['id']}/notificaciones", json=datos_fax).status_code == 422
    assert cliente.post("/api/alertas/999999/notificaciones", json=datos).status_code == 404


def test_js_y_css_se_revalidan(cliente):
    # Como en nginx.conf: después de una actualización el navegador no debe usar versiones viejas
    if not (config.DIR_FRONTEND / "index.html").exists():
        pytest.skip("sin la carpeta del frontend")
    assert cliente.get("/js/protocolo.js").headers["cache-control"] == "no-cache"
    assert cliente.get("/css/estilos.css").headers["cache-control"] == "no-cache"

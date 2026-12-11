"""Pruebas de la API de la plataforma con el modelo y los datos reales del repositorio.

Usan un almacén temporal (ver conftest.py), así que no modifican el historial real.
"""

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import alertas, config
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
    for clave in ("total_analisis", "total_filamentos", "alertas_pendientes", "por_fuente", "serie", "ultimos"):
        assert clave in r
    assert str(config.DIR_ALMACEN) != ""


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

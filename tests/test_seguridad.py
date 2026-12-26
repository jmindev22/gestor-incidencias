import re
from pathlib import Path

import pytest

from gestor.db import get_db

INCIDENCIA = {"titulo": "No hay red", "descripcion": "Desde las nueve", "impacto": "1", "urgencia": "1"}


@pytest.fixture
def con_csrf(app, empleado):
    app.config["WTF_CSRF_ENABLED"] = True
    return empleado


def entrar(client, password, email="ana@example.com", ip="127.0.0.1"):
    return client.post(
        "/login", data={"email": email, "password": password}, environ_overrides={"REMOTE_ADDR": ip}
    )


def registrar(client, numero, password="clave-larga"):
    datos = {"nombre": "Luis", "email": f"luis{numero}@example.com", "password": password}
    return client.post("/registro", data=datos)


def envejecer_intentos(app, tiempo):
    with app.app_context():
        get_db().execute("UPDATE intentos SET creado_en = creado_en - %s::interval", (tiempo,))
        get_db().commit()


@pytest.mark.parametrize("codigo", [{}, {"csrf_token": "inventado"}])
def test_formulario_sin_codigo_valido(con_csrf, codigo):
    respuesta = con_csrf.post("/incidencias/nueva", data=INCIDENCIA | codigo)
    assert respuesta.status_code == 400
    assert "El formulario ha caducado" in respuesta.text
    assert "No hay red" not in con_csrf.get("/incidencias/").text


def test_formulario_con_codigo(con_csrf):
    pagina = con_csrf.get("/incidencias/nueva").text
    codigo = re.search(r'name="csrf_token" value="([^"]+)"', pagina)[1]
    con_csrf.post("/incidencias/nueva", data=INCIDENCIA | {"csrf_token": codigo})
    assert "No hay red" in con_csrf.get("/incidencias/").text


def test_todos_los_formularios_llevan_codigo(app):
    for plantilla in Path(app.root_path, "templates").rglob("*.html"):
        html = plantilla.read_text(encoding="utf-8")
        assert html.count('method="post"') == html.count('name="csrf_token"'), plantilla.name


def test_la_api_no_pide_codigo(con_csrf):
    token = "Falta un token válido"
    assert token in con_csrf.post("/api/incidencias", json=INCIDENCIA).json["error"]


def test_bloqueo_tras_cinco_fallos(app, empleado):
    empleado.post("/logout")
    for _ in range(5):
        assert entrar(empleado, "no-es-esta").status_code == 200

    respuesta = entrar(empleado, "clave-de-ana")
    assert respuesta.status_code == 429
    assert "Demasiados intentos" in respuesta.text

    envejecer_intentos(app, "15 minutes")
    assert entrar(empleado, "clave-de-ana").location == "/"


def test_el_bloqueo_es_por_email_y_conexion(empleado):
    empleado.post("/logout")
    for _ in range(5):
        entrar(empleado, "no-es-esta")

    assert entrar(empleado, "no-es-esta", email="nadie@example.com").status_code == 200
    assert entrar(empleado, "clave-de-ana", ip="10.0.0.2").location == "/"


def test_entrar_bien_borra_los_fallos(empleado):
    for _ in range(2):
        for _ in range(4):
            entrar(empleado, "no-es-esta")
        assert entrar(empleado, "clave-de-ana").location == "/"


def test_limite_de_registros(app, client):
    registrar(client, 0, password="corta")
    for numero in range(5):
        assert registrar(client, numero).location == "/login"

    respuesta = registrar(client, 5)
    assert respuesta.status_code == 429
    assert "Demasiados registros" in respuesta.text

    envejecer_intentos(app, "1 hour")
    assert registrar(client, 5).location == "/login"


def test_los_intentos_antiguos_se_borran(app, empleado):
    entrar(empleado, "no-es-esta")
    envejecer_intentos(app, "2 days")
    entrar(empleado, "no-es-esta")
    with app.app_context():
        assert get_db().execute("SELECT count(*) AS total FROM intentos").fetchone()["total"] == 1

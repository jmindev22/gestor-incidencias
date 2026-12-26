import re

import pytest

from gestor.db import get_db

DATOS = {"titulo": "No imprime", "descripcion": "No responde", "impacto": 1, "urgencia": 2}


def crear_token(cliente):
    pagina = cliente.post("/cuenta/tokens", data={"nombre": "Pruebas"}).text
    return re.search(r'aria-label="Token nuevo" value="([^"]+)"', pagina).group(1)


def con_token(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def ana(empleado):
    return con_token(crear_token(empleado))


@pytest.fixture
def marta(tecnico):
    return con_token(crear_token(tecnico))


@pytest.mark.parametrize("cabecera", [{}, con_token("inventado"), {"Authorization": "Basic abc"}])
def test_sin_token_valido_no_se_entra(empleado, cabecera):
    # La sesión de la web está iniciada, pero la API no la acepta.
    respuesta = empleado.get("/api/incidencias", headers=cabecera)
    assert respuesta.status_code == 401
    assert "token" in respuesta.json["error"]


def test_el_token_solo_se_muestra_una_vez_y_se_guarda_su_hash(app, empleado):
    token = crear_token(empleado)
    assert token not in empleado.get("/cuenta/").text
    with app.app_context():
        assert get_db().execute("SELECT token_hash FROM tokens").fetchone()["token_hash"] != token


def test_anular_un_token(client, empleado, tecnico, ana):
    assert tecnico.post("/cuenta/tokens/1/anular").status_code == 404
    assert client.get("/api/incidencias", headers=ana).status_code == 200
    assert "último uso" in empleado.get("/cuenta/").text
    empleado.post("/cuenta/tokens/1/anular")
    assert client.get("/api/incidencias", headers=ana).status_code == 401


def test_una_cuenta_desactivada_no_puede_usar_la_api(app, client, ana):
    with app.app_context():
        get_db().execute("UPDATE usuarios SET activo = FALSE")
        get_db().commit()
    assert client.get("/api/incidencias", headers=ana).status_code == 401


def test_crear_y_consultar_una_incidencia(client, ana):
    respuesta = client.post("/api/incidencias", json=DATOS, headers=ana)
    assert respuesta.status_code == 201
    incidencia = client.get(respuesta.location, headers=ana).json
    assert incidencia == respuesta.json
    assert incidencia["titulo"] == "No imprime"
    assert incidencia["prioridad"] == 2
    assert incidencia["creada_por"] == "Ana"
    assert incidencia["retrasada"] is False


@pytest.mark.parametrize(
    "cambios, mensaje",
    [
        ({"titulo": None}, "obligatorios"),
        ({"titulo": " "}, "obligatorios"),
        ({"impacto": 7}, "Elige el impacto"),
        ({"impacto": "1"}, "número entero"),
        ({"urgencia": True}, "número entero"),
        ({"equipo_id": 999}, "No puedes elegir ese equipo"),
    ],
)
def test_crear_con_datos_no_validos(client, ana, cambios, mensaje):
    respuesta = client.post("/api/incidencias", json=DATOS | cambios, headers=ana)
    assert respuesta.status_code == 400
    assert mensaje in respuesta.json["error"]


def test_crear_sin_json(client, ana):
    assert client.post("/api/incidencias", data="hola", headers=ana).status_code == 415
    assert client.post("/api/incidencias", json=[1], headers=ana).status_code == 400
    respuesta = client.post("/api/incidencias", data="{", content_type="application/json", headers=ana)
    assert respuesta.status_code == 400
    assert respuesta.json["error"] == "El JSON no es válido."


def test_cada_uno_ve_lo_mismo_que_en_la_web(client, ana, marta):
    ajena = client.post("/api/incidencias", json=DATOS, headers=marta).location
    client.post("/api/incidencias", json=DATOS | {"titulo": "Ratón roto"}, headers=ana)

    prohibida = client.get(ajena, headers=ana)
    assert prohibida.status_code == 403
    assert prohibida.json["error"] == "No tienes permiso."
    assert client.get("/api/incidencias/999", headers=ana).status_code == 404
    propias = client.get("/api/incidencias", headers=ana).json
    assert [incidencia["titulo"] for incidencia in propias["incidencias"]] == ["Ratón roto"]
    assert client.get("/api/incidencias", headers=marta).json["pagina"]["total"] == 2
    assert client.get("/api/incidencias?buscar=raton", headers=marta).json["pagina"]["total"] == 1


def test_equipos(app, client, ana, marta):
    app.test_cli_runner().invoke(args=["cargar-ejemplos"])
    assert client.get("/api/equipos", headers=marta).json["pagina"]["total"] == 12
    propios = client.get("/api/equipos", headers=ana).json["equipos"]
    assert {equipo["codigo"] for equipo in propios} == {"MON-001", "MOV-001", "POR-001"}
    assert client.get(f"/api/equipos/{propios[0]['id']}", headers=ana).json == propios[0]

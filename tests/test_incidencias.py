import pytest

from gestor.db import get_db

DATOS = {"titulo": "No imprime", "descripcion": "La impresora no responde", "impacto": 2, "urgencia": 1}


def crear_incidencia(cliente, **cambios):
    respuesta = cliente.post("/incidencias/nueva", data=DATOS | cambios)
    return respuesta.location


def test_crear_incidencia(empleado):
    url = crear_incidencia(empleado)
    pagina = empleado.get(url).text
    assert "No imprime" in pagina
    assert "Abierta" in pagina
    assert "Alta" in pagina
    assert "impacto medio, urgencia alta" in pagina
    assert "Sin asignar" in pagina


@pytest.mark.parametrize(
    "cambios, mensaje",
    [
        ({"titulo": "  "}, "son obligatorios"),
        ({"impacto": 7}, "Elige el impacto y la urgencia"),
        ({"urgencia": ""}, "Elige el impacto y la urgencia"),
    ],
)
def test_crear_incidencia_no_valida(empleado, cambios, mensaje):
    respuesta = empleado.post("/incidencias/nueva", data=DATOS | cambios)
    assert mensaje in respuesta.text
    assert "No hay incidencias" in empleado.get("/incidencias/").text


def test_un_empleado_no_ve_las_incidencias_de_otros(empleado, tecnico):
    url = crear_incidencia(tecnico, titulo="Servidor caído")
    assert "Servidor caído" not in empleado.get("/incidencias/").text
    assert empleado.get(url).status_code == 403


def test_un_tecnico_ve_todas(empleado, tecnico):
    url = crear_incidencia(empleado)
    assert "No imprime" in tecnico.get("/incidencias/").text
    assert tecnico.get(url).status_code == 200


def test_incidencia_inexistente(empleado):
    assert empleado.get("/incidencias/999").status_code == 404


def test_filtros(tecnico):
    crear_incidencia(tecnico, titulo="Servidor caído", impacto=1, urgencia=1)
    crear_incidencia(tecnico, titulo="Cambiar ratón", impacto=3, urgencia=3)

    pagina = tecnico.get("/incidencias/?prioridad=1").text
    assert "Servidor caído" in pagina
    assert "Cambiar ratón" not in pagina
    assert "No hay incidencias" in tecnico.get("/incidencias/?estado=cerrada").text


def test_las_mas_prioritarias_salen_primero(tecnico):
    crear_incidencia(tecnico, titulo="Cambiar ratón", impacto=3, urgencia=3)
    crear_incidencia(tecnico, titulo="Servidor caído", impacto=1, urgencia=1)
    pagina = tecnico.get("/incidencias/").text
    assert pagina.index("Servidor caído") < pagina.index("Cambiar ratón")


def cambiar_estado(cliente, url, estado):
    return cliente.post(f"{url}/estado", data={"estado": estado}, follow_redirects=True).text


def id_de_usuario(app, email):
    with app.app_context():
        return get_db().execute("SELECT id FROM usuarios WHERE email = %s", (email,)).fetchone()["id"]


def asignar_a_marta(app, tecnico, url):
    tecnico.post(f"{url}/asignar", data={"tecnico_id": id_de_usuario(app, "marta@example.com")})


def test_asignar(app, empleado, tecnico):
    url = crear_incidencia(empleado)
    marta = id_de_usuario(app, "marta@example.com")
    ana = id_de_usuario(app, "ana@example.com")

    assert empleado.post(f"{url}/asignar", data={"tecnico_id": marta}).status_code == 403
    respuesta = tecnico.post(f"{url}/asignar", data={"tecnico_id": ana}, follow_redirects=True)
    assert "Elige un técnico." in respuesta.text
    assert "Sin asignar" in empleado.get(url).text

    tecnico.post(f"{url}/asignar", data={"tecnico_id": marta})
    pagina = empleado.get(url).text
    assert "Marta" in pagina
    assert "Sin asignar" not in pagina


def test_recorrido_completo(app, empleado, tecnico):
    url = crear_incidencia(empleado)
    assert "Asigna un técnico antes" in cambiar_estado(tecnico, url, "en_curso")
    asignar_a_marta(app, tecnico, url)
    assert "Estado cambiado a: en curso" in cambiar_estado(tecnico, url, "en_curso")
    assert "Estado cambiado a: resuelta" in cambiar_estado(tecnico, url, "resuelta")
    assert "Estado cambiado a: abierta" in cambiar_estado(empleado, url, "abierta")
    cambiar_estado(tecnico, url, "en_curso")
    cambiar_estado(tecnico, url, "resuelta")
    assert "Estado cambiado a: cerrada" in cambiar_estado(empleado, url, "cerrada")


def test_la_ayuda_explica_el_siguiente_paso(app, empleado, tecnico):
    url = crear_incidencia(empleado)
    assert "pendiente de que un técnico la empiece" in empleado.get(url).text
    assert "Asígnala a un técnico" in tecnico.get(url).text

    asignar_a_marta(app, tecnico, url)
    assert "Falta empezarla" in tecnico.get(url).text
    cambiar_estado(tecnico, url, "en_curso")
    assert "Marta está trabajando en ella" in empleado.get(url).text
    assert "márcala como resuelta" in tecnico.get(url).text

    cambiar_estado(tecnico, url, "resuelta")
    assert "Comprueba si está arreglado" in empleado.get(url).text
    assert "Falta que Ana confirme" in tecnico.get(url).text

    cambiar_estado(empleado, url, "cerrada")
    assert "No queda nada pendiente" in empleado.get(url).text


def test_cambios_de_estado_no_permitidos(app, empleado, tecnico):
    url = crear_incidencia(empleado)
    asignar_a_marta(app, tecnico, url)
    error = "No puedes hacer ese cambio de estado"
    assert error in cambiar_estado(empleado, url, "en_curso")
    assert error in cambiar_estado(tecnico, url, "resuelta")
    assert error in cambiar_estado(tecnico, url, "inventado")

    cambiar_estado(tecnico, url, "en_curso")
    cambiar_estado(tecnico, url, "resuelta")
    assert error in cambiar_estado(tecnico, url, "abierta")


def test_un_tecnico_puede_cerrar_si_nadie_confirma(app, empleado, tecnico):
    url = crear_incidencia(empleado)
    asignar_a_marta(app, tecnico, url)
    cambiar_estado(tecnico, url, "en_curso")
    cambiar_estado(tecnico, url, "resuelta")
    assert "Estado cambiado a: cerrada" in cambiar_estado(tecnico, url, "cerrada")

    datos = {"impacto": 1, "urgencia": 1}
    respuesta = tecnico.post(f"{url}/prioridad", data=datos, follow_redirects=True)
    assert "No se puede cambiar una incidencia cerrada" in respuesta.text


def test_cambiar_prioridad(empleado, tecnico):
    url = crear_incidencia(empleado, impacto=1, urgencia=1)
    datos = {"impacto": 3, "urgencia": 2}
    assert empleado.post(f"{url}/prioridad", data=datos).status_code == 403

    tecnico.post(f"{url}/prioridad", data=datos)
    assert "impacto bajo, urgencia media" in empleado.get(url).text

    respuesta = tecnico.post(f"{url}/prioridad", data={"impacto": 9, "urgencia": 1}, follow_redirects=True)
    assert "Elige el impacto y la urgencia" in respuesta.text


def test_fecha_de_resolucion(app, empleado, tecnico):
    def resuelta_en():
        with app.app_context():
            return get_db().execute("SELECT resuelta_en FROM incidencias").fetchone()["resuelta_en"]

    url = crear_incidencia(empleado)
    asignar_a_marta(app, tecnico, url)
    cambiar_estado(tecnico, url, "en_curso")
    cambiar_estado(tecnico, url, "resuelta")
    assert resuelta_en() is not None
    cambiar_estado(empleado, url, "abierta")
    assert resuelta_en() is None


def test_comentarios(empleado, tecnico):
    url = crear_incidencia(empleado)
    tecnico.post(f"{url}/comentar", data={"texto": "¿Está encendida?"})
    empleado.post(f"{url}/comentar", data={"texto": "<b>Sí</b>"})
    empleado.post(f"{url}/comentar", data={"texto": "   "})

    pagina = empleado.get(url).text
    assert "¿Está encendida?" in pagina
    assert "&lt;b&gt;Sí&lt;/b&gt;" in pagina
    assert "El comentario está vacío" in pagina


def test_no_se_comenta_en_incidencias_de_otros(empleado, tecnico):
    url = crear_incidencia(tecnico)
    assert empleado.post(f"{url}/comentar", data={"texto": "Hola"}).status_code == 403

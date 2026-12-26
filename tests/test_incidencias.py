import pytest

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

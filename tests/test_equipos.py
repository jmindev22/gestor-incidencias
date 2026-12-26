import pytest

from gestor.db import get_db

EQUIPO = {
    "codigo": "por-010",
    "tipo": "portatil",
    "marca": "Lenovo",
    "modelo": "ThinkPad",
    "numero_serie": "",
    "estado": "disponible",
    "ubicacion": "Almacén",
    "usuario_id": "",
}
INCIDENCIA = {"titulo": "No arranca", "descripcion": "Se queda en negro", "impacto": 2, "urgencia": 2}


@pytest.fixture
def ejemplos(app, empleado, tecnico):
    """Carga los equipos de ejemplo y devuelve el id de cada código."""
    app.test_cli_runner().invoke(args=["cargar-ejemplos"])
    with app.app_context():
        filas = get_db().execute("SELECT id, codigo FROM equipos").fetchall()
    return {fila["codigo"]: fila["id"] for fila in filas}


def test_cargar_ejemplos_no_los_repite(app, ejemplos):
    assert len(ejemplos) == 12
    assert "añadidos: 0" in app.test_cli_runner().invoke(args=["cargar-ejemplos"]).output


def test_cargar_ejemplos_sin_usuarios(app):
    assert "añadidos: 12" in app.test_cli_runner().invoke(args=["cargar-ejemplos"]).output


def test_crear_y_editar_un_equipo(tecnico):
    url = tecnico.post("/equipos/nuevo", data=EQUIPO).location
    assert "POR-010" in tecnico.get(url).text
    assert 'value="ThinkPad"' in tecnico.get(f"{url}/editar").text

    tecnico.post(f"{url}/editar", data=EQUIPO | {"modelo": "ThinkPad E14", "estado": "retirado"})
    pagina = tecnico.get(url).text
    assert "ThinkPad E14" in pagina
    assert "Retirado" in pagina
    assert "Abrir incidencia" not in pagina


@pytest.mark.parametrize(
    "cambios, mensaje",
    [
        ({"codigo": " "}, "son obligatorios"),
        ({"tipo": "tostadora"}, "Elige el tipo y el estado"),
        ({"estado": "asignado"}, "Elige a quién se asigna"),
        ({"usuario_id": 1}, "no puede tener usuario"),
        ({"estado": "asignado", "usuario_id": 999}, "No puedes elegir ese usuario"),
    ],
)
def test_equipo_no_valido(tecnico, cambios, mensaje):
    assert mensaje in tecnico.post("/equipos/nuevo", data=EQUIPO | cambios).text
    assert "No hay equipos" in tecnico.get("/equipos/").text


def test_no_se_repite_el_codigo(tecnico):
    tecnico.post("/equipos/nuevo", data=EQUIPO)
    assert "Ya existe un equipo" in tecnico.post("/equipos/nuevo", data=EQUIPO).text


def test_un_empleado_solo_ve_sus_equipos(empleado, ejemplos):
    pagina = empleado.get("/equipos/").text
    assert "POR-001" in pagina
    assert "POR-002" not in pagina
    assert "Nuevo equipo" not in pagina
    assert empleado.get(f"/equipos/{ejemplos['POR-001']}").status_code == 200
    assert empleado.get(f"/equipos/{ejemplos['POR-002']}").status_code == 403
    assert empleado.get("/equipos/999").status_code == 404


def test_un_empleado_no_puede_editar(empleado, ejemplos):
    assert empleado.post("/equipos/nuevo", data=EQUIPO).status_code == 403
    assert empleado.post(f"/equipos/{ejemplos['POR-001']}/editar", data=EQUIPO).status_code == 403


def test_filtrar_equipos(tecnico, ejemplos):
    pagina = tecnico.get("/equipos/?tipo=impresora&estado=comun").text
    assert "IMP-001" in pagina
    assert "ROU-001" not in pagina


def test_equipos_que_puede_elegir_un_empleado(empleado, ejemplos):
    pagina = empleado.get("/incidencias/nueva").text
    assert "POR-001" in pagina
    assert "IMP-001" in pagina
    assert "SOB-001" not in pagina

    datos = INCIDENCIA | {"equipo_id": ejemplos["SOB-001"]}
    assert "No puedes elegir ese equipo" in empleado.post("/incidencias/nueva", data=datos).text


def test_la_incidencia_queda_unida_al_equipo(empleado, tecnico, ejemplos):
    portatil, impresora = ejemplos["POR-001"], ejemplos["IMP-001"]
    url = empleado.post("/incidencias/nueva", data=INCIDENCIA | {"equipo_id": portatil}).location
    assert f'href="/equipos/{portatil}"' in empleado.get(url).text
    assert "No arranca" in empleado.get(f"/equipos/{portatil}").text

    url = empleado.post("/incidencias/nueva", data=INCIDENCIA | {"equipo_id": impresora}).location
    pagina = empleado.get(url).text
    assert "IMP-001" in pagina
    assert f'href="/equipos/{impresora}"' not in pagina
    assert "No arranca" in tecnico.get(f"/equipos/{impresora}").text


def test_un_empleado_no_ve_averias_de_otros_en_su_equipo(empleado, tecnico, ejemplos):
    portatil = ejemplos["POR-001"]
    tecnico.post("/incidencias/nueva", data=INCIDENCIA | {"titulo": "Revisión", "equipo_id": portatil})
    assert "Revisión" in tecnico.get(f"/equipos/{portatil}").text
    assert "Revisión" not in empleado.get(f"/equipos/{portatil}").text

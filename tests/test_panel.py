import re

import pytest

from gestor.db import get_db


def crear(app, titulo, creador, tecnico=None, estado="abierta", impacto=2, urgencia=2, horas=0, resuelta_hace=None):
    """Inserta una incidencia creada hace las horas indicadas."""
    with app.app_context():
        conexion = get_db()
        incidencia = conexion.execute(
            """
            INSERT INTO incidencias (titulo, descripcion, estado, impacto, urgencia, creada_por, tecnico_id,
                                     creada_en, resuelta_en)
            VALUES (%s, 'Prueba', %s, %s, %s,
                    (SELECT id FROM usuarios WHERE nombre = %s), (SELECT id FROM usuarios WHERE nombre = %s),
                    now() - make_interval(hours => %s), now() - make_interval(hours => %s))
            RETURNING id
            """,
            (titulo, estado, impacto, urgencia, creador, tecnico, horas, resuelta_hace),
        ).fetchone()
        conexion.commit()
        return f"/incidencias/{incidencia['id']}"


def tarjetas(cliente):
    """Devuelve el número de cada tarjeta del panel."""
    encontradas = re.findall(
        r'display-5">(\d+)</div>\s*<div class="text-secondary">([^<]+)<', cliente.get("/").text
    )
    return {texto: int(numero) for numero, texto in encontradas}


@pytest.fixture
def incidencias(app, empleado, tecnico, otro_tecnico):
    crear(app, "Nueva", "Ana")
    crear(app, "Olvidada", "Ana", horas=25)
    crear(app, "De Marta", "Ana", "Marta", "en_curso")
    crear(app, "De Pablo", "Marta", "Pablo", "en_curso", horas=30)
    crear(app, "Arreglada", "Ana", "Marta", "resuelta", horas=50, resuelta_hace=40)
    crear(app, "Terminada", "Ana", "Marta", "cerrada", horas=50, resuelta_hace=10)


def test_panel_del_empleado(empleado, incidencias):
    assert tarjetas(empleado) == {"Sin resolver": 3, "Esperan tu confirmación": 1}
    assert "De Pablo" not in empleado.get("/").text


def test_panel_del_tecnico(tecnico, incidencias):
    assert tarjetas(tecnico) == {"Asignadas a ti": 1, "Sin técnico": 2, "Con retraso": 2}
    pagina = tecnico.get("/").text
    assert pagina.index("Olvidada") < pagina.index("Nueva</a>")
    assert "De Pablo" not in pagina


def test_panel_del_administrador(admin, incidencias):
    assert tarjetas(admin) == {
        "Abiertas": 2, "En curso": 2, "Resueltas": 1, "Cerradas": 1, "Sin técnico": 2, "Con retraso": 2,
    }
    pagina = admin.get("/").text
    assert "Marta <strong>1</strong>" in pagina
    assert "Pablo <strong>1</strong>" in pagina


def test_panel_vacio(empleado):
    assert "No hay nada pendiente" in empleado.get("/").text


@pytest.mark.parametrize(
    "mostrar, titulos",
    [
        ("sin_resolver", {"Nueva", "Olvidada", "De Marta", "De Pablo"}),
        ("asignadas", {"De Marta"}),
        ("sin_tecnico", {"Nueva", "Olvidada"}),
        ("retrasadas", {"Olvidada", "De Pablo"}),
    ],
)
def test_las_tarjetas_llevan_al_listado_filtrado(tecnico, incidencias, mostrar, titulos):
    pagina = tecnico.get(f"/incidencias/?mostrar={mostrar}").text
    assert set(re.findall(r'href="/incidencias/\d+">([^<]+)<', pagina)) == titulos


@pytest.mark.parametrize(
    "impacto, urgencia, plazo", [(1, 1, 4), (1, 2, 8), (2, 2, 24), (2, 3, 72), (3, 3, 168)]
)
def test_plazo_segun_la_prioridad(app, empleado, impacto, urgencia, plazo):
    a_tiempo = crear(app, "A tiempo", "Ana", impacto=impacto, urgencia=urgencia, horas=plazo - 1)
    tarde = crear(app, "Tarde", "Ana", impacto=impacto, urgencia=urgencia, horas=plazo + 1)
    assert "Con retraso" not in empleado.get(a_tiempo).text
    assert "Con retraso" in empleado.get(tarde).text


def test_resuelta_a_tiempo_o_fuera_de_plazo(app, empleado):
    a_tiempo = crear(app, "Bien", "Ana", estado="resuelta", horas=100, resuelta_hace=90)
    tarde = crear(app, "Mal", "Ana", estado="cerrada", horas=100, resuelta_hace=10)
    assert "resuelta a tiempo" in empleado.get(a_tiempo).text
    assert "resuelta fuera de plazo" in empleado.get(tarde).text

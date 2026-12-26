import csv

import pytest

from gestor.db import get_db

DATOS = {"titulo": "No imprime", "descripcion": "La impresora no responde", "impacto": 2, "urgencia": 1}


def crear_incidencia(cliente, **cambios):
    return cliente.post("/incidencias/nueva", data=DATOS | cambios).location


def leer_csv(respuesta):
    return list(csv.reader(respuesta.data.decode("utf-8-sig").splitlines(), delimiter=";"))


@pytest.fixture
def muchas(app, empleado):
    """Crea 45 incidencias, tres páginas."""
    with app.app_context():
        conexion = get_db()
        conexion.execute(
            """
            INSERT INTO incidencias (titulo, descripcion, impacto, urgencia, creada_por)
            SELECT 'Aviso ' || n || '.', 'Prueba', 2, 2, (SELECT id FROM usuarios LIMIT 1)
            FROM generate_series(1, 45) AS n
            """
        )
        conexion.commit()


@pytest.mark.parametrize("texto", ["avería", "AVERIA", "router", "2"])
def test_buscar_incidencias(empleado, texto):
    crear_incidencia(empleado)
    crear_incidencia(empleado, titulo="Avería en la red", descripcion="Fallo del router")
    pagina = empleado.get("/incidencias/", query_string={"buscar": texto}).text
    assert "Avería en la red" in pagina
    assert "No imprime" not in pagina


def test_buscar_simbolos_no_devuelve_todo(empleado):
    crear_incidencia(empleado)
    assert "No hay incidencias" in empleado.get("/incidencias/?buscar=%25").text


def test_buscar_no_enseña_incidencias_de_otros(empleado, tecnico):
    crear_incidencia(tecnico, titulo="Servidor caído")
    assert "Servidor caído" not in empleado.get("/incidencias/?buscar=servidor").text
    assert "Servidor caído" not in empleado.get("/incidencias/?buscar=1").text


def test_buscar_equipos(app, tecnico, empleado):
    app.test_cli_runner().invoke(args=["cargar-ejemplos"])
    pagina = tecnico.get("/equipos/?buscar=hp probook").text
    assert "POR-002" in pagina
    assert "IMP-001" not in pagina
    assert "MOV-001" in tecnico.get("/equipos/?buscar=ana").text


def test_paginas(empleado, muchas):
    primera = empleado.get("/incidencias/?orden=numero").text
    assert "Aviso 20." in primera
    assert "Aviso 21." not in primera
    assert "45 resultados" in primera
    assert "Aviso 45." in empleado.get("/incidencias/?orden=numero&pagina=3").text


@pytest.mark.parametrize("pagina, aviso", [("0", "Aviso 1."), ("-5", "Aviso 1."), ("hola", "Aviso 1."), ("99", "Aviso 45.")])
def test_pagina_fuera_de_rango(empleado, muchas, pagina, aviso):
    assert aviso in empleado.get(f"/incidencias/?orden=numero&pagina={pagina}").text


def test_cambiar_de_pagina_conserva_los_filtros(empleado, muchas):
    pagina = empleado.get("/incidencias/?buscar=aviso&estado=abierta&orden=fecha&sentido=desc").text
    assert "buscar=aviso&amp;estado=abierta&amp;orden=fecha&amp;sentido=desc&amp;pagina=2" in pagina


def test_exportar_incidencias_con_filtros_y_todas_las_paginas(empleado, tecnico, muchas):
    crear_incidencia(empleado, titulo="Avería; urgente")
    respuesta = tecnico.get("/incidencias/exportar?buscar=aviso")
    assert respuesta.mimetype == "text/csv"
    assert len(leer_csv(respuesta)) == 46
    filas = leer_csv(tecnico.get("/incidencias/exportar?buscar=averia"))
    assert filas[1][1] == "Avería; urgente"


def test_exportar_no_deja_pasar_formulas(empleado, tecnico):
    crear_incidencia(empleado, titulo="=1+1")
    assert leer_csv(tecnico.get("/incidencias/exportar"))[1][1] == "'=1+1"


def test_exportar_equipos(app, tecnico):
    app.test_cli_runner().invoke(args=["cargar-ejemplos"])
    filas = leer_csv(tecnico.get("/equipos/exportar?tipo=impresora"))
    assert [fila[0] for fila in filas] == ["Código", "IMP-001", "IMP-002"]


def test_un_empleado_no_puede_exportar(empleado):
    assert empleado.get("/incidencias/exportar").status_code == 403
    assert empleado.get("/equipos/exportar").status_code == 403
    assert "Exportar CSV" not in empleado.get("/incidencias/").text

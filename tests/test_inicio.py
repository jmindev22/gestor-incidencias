from gestor.db import get_db


def test_inicio_pide_iniciar_sesion(client):
    respuesta = client.get("/")
    assert respuesta.status_code == 302
    assert respuesta.location == "/login"


def test_inicio_sin_incidencias(empleado):
    respuesta = empleado.get("/")
    assert respuesta.status_code == 200
    assert "Incidencias abiertas: 0" in respuesta.text


def test_inicio_solo_cuenta_las_abiertas(app, empleado):
    with app.app_context():
        conexion = get_db()
        ana = conexion.execute("SELECT id FROM usuarios").fetchone()
        for estado in ("abierta", "abierta", "cerrada"):
            conexion.execute(
                "INSERT INTO incidencias (titulo, descripcion, estado, impacto, urgencia, creada_por)"
                " VALUES ('No imprime', 'La impresora no responde', %s, 2, 2, %s)",
                (estado, ana["id"]),
            )
        conexion.commit()

    assert "Incidencias abiertas: 2" in empleado.get("/").text


def test_init_db_avisa_si_las_tablas_ya_existen(app):
    resultado = app.test_cli_runner().invoke(args=["init-db"])
    assert resultado.exit_code == 1
    assert "Las tablas ya existen" in resultado.output

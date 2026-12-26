def test_inicio_pide_iniciar_sesion(client):
    respuesta = client.get("/")
    assert respuesta.status_code == 302
    assert respuesta.location == "/login"


def test_init_db_avisa_si_las_tablas_ya_existen(app):
    resultado = app.test_cli_runner().invoke(args=["init-db"])
    assert resultado.exit_code == 1
    assert "Las tablas ya existen" in resultado.output

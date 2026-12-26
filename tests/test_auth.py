import pytest

from gestor.db import get_db


def buscar_usuario(app, email):
    with app.app_context():
        return get_db().execute("SELECT * FROM usuarios WHERE email = %s", (email,)).fetchone()


def test_registro_crea_un_empleado(app, client):
    respuesta = client.post(
        "/registro",
        data={"nombre": "Luis", "email": " Luis@Example.com ", "password": "clave-de-luis", "rol": "tecnico"},
    )
    assert respuesta.location == "/login"

    usuario = buscar_usuario(app, "luis@example.com")
    assert usuario["rol"] == "empleado"
    assert usuario["password_hash"] != "clave-de-luis"


@pytest.mark.parametrize(
    "nombre, email, password, mensaje",
    [
        (" ", "luis@example.com", "clave-de-luis", "son obligatorios"),
        ("Luis", "luis@example.com", "corta", "al menos 8 caracteres"),
        ("Ana", "ana@example.com", "otra-clave", "Ya existe una cuenta"),
    ],
)
def test_registro_con_datos_no_validos(empleado, nombre, email, password, mensaje):
    datos = {"nombre": nombre, "email": email, "password": password}
    assert mensaje in empleado.post("/registro", data=datos).text


def test_login_y_logout(empleado):
    assert "Ana (empleado)" in empleado.get("/").text

    empleado.post("/logout")
    assert empleado.get("/").location == "/login"


@pytest.mark.parametrize("email", ["ana@example.com", "nadie@example.com"])
def test_login_incorrecto(empleado, email):
    empleado.post("/logout")
    respuesta = empleado.post("/login", data={"email": email, "password": "no-es-esta"})
    assert "Email o contraseña incorrectos" in respuesta.text
    assert empleado.get("/").location == "/login"


@pytest.mark.parametrize("comando, rol", [("crear-tecnico", "técnico"), ("crear-admin", "administrador")])
def test_crear_cuentas_desde_la_consola(app, client, comando, rol):
    datos = [comando, "--nombre", "Marta", "--email", "marta@example.com", "--password", "clave-de-marta"]
    runner = app.test_cli_runner()
    assert f"Cuenta de {rol} creada" in runner.invoke(args=datos).output
    assert "Ya existe una cuenta" in runner.invoke(args=datos).output

    client.post("/login", data={"email": "marta@example.com", "password": "clave-de-marta"})
    assert f"Marta ({rol})" in client.get("/").text

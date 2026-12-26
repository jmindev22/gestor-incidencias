import os

import pytest

from gestor import create_app
from gestor.auth import crear_usuario
from gestor.db import get_db, init_db

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql://gestor:gestor_dev@localhost:5432/gestor_incidencias_test",
)


@pytest.fixture
def app():
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE_URL": TEST_DATABASE_URL,
        "WTF_CSRF_ENABLED": False,
    })
    with app.app_context():
        get_db().execute("DROP TABLE IF EXISTS intentos, tokens, historial, comentarios, incidencias, equipos, usuarios")
        init_db()
    return app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def empleado(app, client):
    """Cliente con la sesión iniciada como Ana, una empleada."""
    with app.app_context():
        crear_usuario("Ana", "ana@example.com", "clave-de-ana")
    client.post("/login", data={"email": "ana@example.com", "password": "clave-de-ana"})
    return client


def cliente_con_sesion(app, nombre, rol):
    email = f"{nombre.lower()}@example.com"
    with app.app_context():
        crear_usuario(nombre, email, "clave-de-prueba", rol)
    cliente = app.test_client()
    cliente.post("/login", data={"email": email, "password": "clave-de-prueba"})
    return cliente


@pytest.fixture
def tecnico(app):
    return cliente_con_sesion(app, "Marta", "tecnico")


@pytest.fixture
def otro_tecnico(app):
    return cliente_con_sesion(app, "Pablo", "tecnico")


@pytest.fixture
def admin(app):
    return cliente_con_sesion(app, "Elena", "admin")

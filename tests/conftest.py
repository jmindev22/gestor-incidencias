import os

import pytest

from gestor import create_app
from gestor.db import get_db, init_db

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql://gestor:gestor_dev@localhost:5432/gestor_incidencias_test",
)


@pytest.fixture
def app():
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE_URL": TEST_DATABASE_URL})
    with app.app_context():
        get_db().execute("DROP TABLE IF EXISTS comentarios, incidencias, equipos, usuarios")
        init_db()
    return app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def empleado(client):
    """Cliente con la sesión iniciada como Ana, una empleada."""
    datos = {"nombre": "Ana", "email": "ana@example.com", "password": "clave-de-ana"}
    client.post("/registro", data=datos)
    client.post("/login", data=datos)
    return client

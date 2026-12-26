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
    app = create_app(TEST_DATABASE_URL)
    app.config["TESTING"] = True
    with app.app_context():
        get_db().execute("DROP TABLE IF EXISTS comentarios, incidencias, equipos, usuarios")
        init_db()
    return app


@pytest.fixture
def client(app):
    return app.test_client()

import os

from flask import Flask

from . import api, auth, cuenta, db, equipos, incidencias, panel, usuarios


def create_app(config=None):
    app = Flask(__name__)
    if config is None:
        config = {
            "DATABASE_URL": os.environ["DATABASE_URL"],
            "SECRET_KEY": os.environ["SECRET_KEY"],
        }
    app.config.update(config)
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.json.ensure_ascii = False
    app.json.mimetype = "application/json; charset=utf-8"
    app.json.sort_keys = False

    db.init_app(app)
    app.register_blueprint(auth.bp)
    app.register_blueprint(incidencias.bp)
    app.register_blueprint(equipos.bp)
    app.register_blueprint(usuarios.bp)
    app.register_blueprint(cuenta.bp)
    app.register_blueprint(api.bp)
    app.cli.add_command(auth.crear_tecnico)
    app.cli.add_command(auth.crear_admin)
    app.cli.add_command(equipos.cargar_ejemplos)
    app.add_url_rule("/", "inicio", panel.inicio)

    return app

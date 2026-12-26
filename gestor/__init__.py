import os

from flask import Flask, render_template
from flask_wtf.csrf import CSRFError, CSRFProtect

from . import api, auth, cuenta, db, equipos, incidencias, panel, usuarios

csrf = CSRFProtect()


def create_app(config=None):
    app = Flask(__name__)
    if config is None:
        config = {
            "DATABASE_URL": os.environ["DATABASE_URL"],
            "SECRET_KEY": os.environ["SECRET_KEY"],
        }
    app.config.update(config)
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["WTF_CSRF_TIME_LIMIT"] = None  # El código dura lo mismo que la sesión.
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
    csrf.init_app(app)
    csrf.exempt(api.bp)  # La API usa tokens, no la cookie de sesión.
    app.register_error_handler(CSRFError, formulario_caducado)
    app.cli.add_command(auth.crear_tecnico)
    app.cli.add_command(auth.crear_admin)
    app.cli.add_command(equipos.cargar_ejemplos)
    app.add_url_rule("/", "inicio", panel.inicio)

    return app


def formulario_caducado(error):
    return render_template("formulario_caducado.html"), 400

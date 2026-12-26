import os

from flask import Flask, render_template

from . import auth, db, equipos, incidencias, usuarios


def create_app(config=None):
    app = Flask(__name__)
    if config is None:
        config = {
            "DATABASE_URL": os.environ["DATABASE_URL"],
            "SECRET_KEY": os.environ["SECRET_KEY"],
        }
    app.config.update(config)
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    db.init_app(app)
    app.register_blueprint(auth.bp)
    app.register_blueprint(incidencias.bp)
    app.register_blueprint(equipos.bp)
    app.register_blueprint(usuarios.bp)
    app.cli.add_command(auth.crear_tecnico)
    app.cli.add_command(auth.crear_admin)
    app.cli.add_command(equipos.cargar_ejemplos)

    @app.route("/")
    @auth.login_required
    def inicio():
        fila = db.get_db().execute(
            "SELECT count(*) AS total FROM incidencias WHERE estado = 'abierta'"
        ).fetchone()
        return render_template("inicio.html", abiertas=fila["total"])

    return app

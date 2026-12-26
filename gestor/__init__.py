import os

from flask import Flask, render_template

from . import db


def create_app(database_url=None):
    app = Flask(__name__)
    app.config["DATABASE_URL"] = database_url or os.environ["DATABASE_URL"]

    db.init_app(app)

    @app.route("/")
    def inicio():
        fila = db.get_db().execute(
            "SELECT count(*) AS total FROM incidencias WHERE estado = 'abierta'"
        ).fetchone()
        return render_template("inicio.html", abiertas=fila["total"])

    return app

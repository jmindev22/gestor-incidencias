import click
import psycopg
from flask import current_app, g
from flask.cli import with_appcontext
from psycopg.rows import dict_row


def get_db():
    if "db" not in g:
        g.db = psycopg.connect(current_app.config["DATABASE_URL"], row_factory=dict_row)
    return g.db


def close_db(error=None):
    conexion = g.pop("db", None)
    if conexion is not None:
        conexion.close()


def init_db():
    conexion = get_db()
    with current_app.open_resource("schema.sql", "r") as archivo:
        conexion.execute(archivo.read())
    conexion.commit()


@click.command("init-db")
@with_appcontext
def init_db_command():
    """Crea las tablas de la base de datos."""
    try:
        init_db()
    except psycopg.errors.DuplicateTable:
        raise click.ClickException("Las tablas ya existen.")
    click.echo("Tablas creadas.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)

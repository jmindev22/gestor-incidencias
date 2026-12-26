from functools import wraps

import click
import psycopg
from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for
from flask.cli import with_appcontext
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db

bp = Blueprint("auth", __name__)

ROLES = {"empleado": "empleado", "tecnico": "técnico", "admin": "administrador"}


@bp.app_context_processor
def textos():
    return {"roles": ROLES}


def crear_usuario(nombre, email, password, rol="empleado"):
    conexion = get_db()
    conexion.execute(
        "INSERT INTO usuarios (nombre, email, password_hash, rol) VALUES (%s, %s, %s, %s)",
        (nombre, email, generate_password_hash(password), rol),
    )
    conexion.commit()


def validar_registro(nombre, email, password):
    if not nombre or not email:
        return "El nombre y el email son obligatorios."
    if len(password) < 8:
        return "La contraseña debe tener al menos 8 caracteres."
    return None


@bp.before_app_request
def cargar_usuario():
    g.usuario = None
    if "usuario_id" in session:
        g.usuario = get_db().execute(
            "SELECT id, nombre, email, rol FROM usuarios WHERE id = %s",
            (session["usuario_id"],),
        ).fetchone()


def login_required(vista):
    @wraps(vista)
    def comprobar(**kwargs):
        if g.usuario is None:
            return redirect(url_for("auth.login"))
        return vista(**kwargs)

    return comprobar


def tecnico_required(vista):
    @wraps(vista)
    @login_required
    def comprobar(**kwargs):
        if g.usuario["rol"] != "tecnico":
            abort(403)
        return vista(**kwargs)

    return comprobar


def soporte_required(vista):
    """Solo para técnicos y administradores."""
    @wraps(vista)
    @login_required
    def comprobar(**kwargs):
        if g.usuario["rol"] == "empleado":
            abort(403)
        return vista(**kwargs)

    return comprobar


@bp.route("/registro", methods=("GET", "POST"))
def registro():
    if request.method == "POST":
        nombre = request.form["nombre"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        error = validar_registro(nombre, email, password)
        if error is None:
            try:
                crear_usuario(nombre, email, password)
            except psycopg.errors.UniqueViolation:
                error = "Ya existe una cuenta con ese email."

        if error is None:
            flash("Cuenta creada. Ya puedes iniciar sesión.", "success")
            return redirect(url_for("auth.login"))
        flash(error, "danger")

    return render_template("registro.html")


@bp.route("/login", methods=("GET", "POST"))
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        usuario = get_db().execute(
            "SELECT id, password_hash FROM usuarios WHERE email = %s", (email,)
        ).fetchone()

        if usuario and check_password_hash(usuario["password_hash"], request.form["password"]):
            session.clear()
            session["usuario_id"] = usuario["id"]
            return redirect(url_for("inicio"))
        flash("Email o contraseña incorrectos.", "danger")

    return render_template("login.html")


@bp.route("/logout", methods=("POST",))
def logout():
    session.clear()
    return redirect(url_for("auth.login"))


@click.command("crear-tecnico")
@click.option("--nombre", prompt="Nombre")
@click.option("--email", prompt="Email")
@click.password_option("--password", prompt="Contraseña", confirmation_prompt="Repite la contraseña")
@with_appcontext
def crear_tecnico(nombre, email, password):
    """Crea un usuario con rol de técnico."""
    crear_desde_consola(nombre, email, password, "tecnico")


@click.command("crear-admin")
@click.option("--nombre", prompt="Nombre")
@click.option("--email", prompt="Email")
@click.password_option("--password", prompt="Contraseña", confirmation_prompt="Repite la contraseña")
@with_appcontext
def crear_admin(nombre, email, password):
    """Crea un usuario con rol de administrador."""
    crear_desde_consola(nombre, email, password, "admin")


def crear_desde_consola(nombre, email, password, rol):
    nombre = nombre.strip()
    email = email.strip().lower()
    error = validar_registro(nombre, email, password)
    if error:
        raise click.ClickException(error)
    try:
        crear_usuario(nombre, email, password, rol)
    except psycopg.errors.UniqueViolation:
        raise click.ClickException("Ya existe una cuenta con ese email.")
    click.echo(f"Cuenta de {ROLES[rol]} creada: {email}")

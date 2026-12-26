import hashlib
import secrets

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .auth import login_required
from .db import get_db

bp = Blueprint("cuenta", __name__, url_prefix="/cuenta")


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def mostrar_cuenta(token_nuevo=None):
    tokens = get_db().execute(
        "SELECT id, nombre, creado_en, usado_en FROM tokens WHERE usuario_id = %s ORDER BY id",
        (g.usuario["id"],),
    ).fetchall()
    return render_template("cuenta.html", tokens=tokens, token_nuevo=token_nuevo)


@bp.route("/")
@login_required
def inicio():
    return mostrar_cuenta()


@bp.route("/tokens", methods=("POST",))
@login_required
def crear_token():
    nombre = request.form["nombre"].strip()
    if not nombre:
        flash("Escribe para qué vas a usar el token.", "danger")
        return redirect(url_for("cuenta.inicio"))

    token = secrets.token_urlsafe(32)
    conexion = get_db()
    conexion.execute(
        "INSERT INTO tokens (usuario_id, nombre, token_hash) VALUES (%s, %s, %s)",
        (g.usuario["id"], nombre, hash_token(token)),
    )
    conexion.commit()
    return mostrar_cuenta(token_nuevo=token)


@bp.route("/tokens/<int:token_id>/anular", methods=("POST",))
@login_required
def anular_token(token_id):
    conexion = get_db()
    borrado = conexion.execute(
        "DELETE FROM tokens WHERE id = %s AND usuario_id = %s", (token_id, g.usuario["id"])
    )
    if borrado.rowcount == 0:
        abort(404)
    conexion.commit()
    flash("Token anulado.", "success")
    return redirect(url_for("cuenta.inicio"))

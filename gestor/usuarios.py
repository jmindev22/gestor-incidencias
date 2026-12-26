import psycopg
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .auth import ROLES, admin_required, crear_usuario, validar_registro
from .db import get_db

bp = Blueprint("usuarios", __name__, url_prefix="/usuarios")


def contar_pendientes():
    return get_db().execute("SELECT count(*) AS total FROM usuarios WHERE pendiente").fetchone()["total"]


@bp.app_context_processor
def textos():
    return {"contar_pendientes": contar_pendientes}


@bp.route("/")
@admin_required
def listado():
    usuarios = get_db().execute(
        """
        SELECT id, nombre, email, rol, activo, pendiente FROM usuarios
        ORDER BY pendiente DESC, activo DESC, lower(nombre)
        """
    ).fetchall()
    return render_template("usuarios/listado.html", usuarios=usuarios)


@bp.route("/nuevo", methods=("GET", "POST"))
@admin_required
def nuevo():
    if request.method == "POST":
        nombre = request.form["nombre"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        rol = request.form.get("rol")
        if rol not in ROLES:
            abort(400)

        error = validar_registro(nombre, email, password)
        if error is None:
            try:
                crear_usuario(nombre, email, password, rol, cambiar_password=True)
            except psycopg.errors.UniqueViolation:
                get_db().rollback()
                error = "Ya existe una cuenta con ese email."
        if error is None:
            flash("Cuenta creada. Tendrá que cambiar la contraseña al entrar.", "success")
            return redirect(url_for("usuarios.listado"))
        flash(error, "danger")
    return render_template("usuarios/nuevo.html")


@bp.route("/<int:usuario_id>/eliminar", methods=("POST",))
@admin_required
def eliminar(usuario_id):
    if usuario_id == g.usuario["id"]:
        flash("No puedes eliminar tu propia cuenta.", "danger")
        return redirect(url_for("usuarios.listado"))

    conexion = get_db()
    try:
        usuario = conexion.execute(
            "DELETE FROM usuarios WHERE id = %s RETURNING nombre", (usuario_id,)
        ).fetchone()
    except psycopg.errors.ForeignKeyViolation:
        conexion.rollback()
        flash("Esa cuenta tiene incidencias, comentarios o equipos a su nombre. Desactívala.", "danger")
        return redirect(url_for("usuarios.listado"))
    if usuario is None:
        abort(404)
    conexion.commit()
    flash(f"Cuenta de {usuario['nombre']} eliminada.", "success")
    return redirect(url_for("usuarios.listado"))


@bp.route("/<int:usuario_id>/editar", methods=("POST",))
@admin_required
def editar(usuario_id):
    rol = request.form.get("rol")
    activo = request.form.get("activo")
    if rol not in ROLES or activo not in ("si", "no"):
        abort(400)

    if usuario_id == g.usuario["id"]:
        flash("No puedes cambiar tu propio rol ni desactivar tu cuenta.", "danger")
        return redirect(url_for("usuarios.listado"))

    conexion = get_db()
    usuario = conexion.execute(
        "UPDATE usuarios SET rol = %s, activo = %s, pendiente = FALSE WHERE id = %s RETURNING nombre",
        (rol, activo == "si", usuario_id),
    ).fetchone()
    if usuario is None:
        abort(404)
    conexion.commit()
    flash(f"Cuenta de {usuario['nombre']} actualizada.", "success")
    return redirect(url_for("usuarios.listado"))

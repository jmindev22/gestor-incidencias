import psycopg
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .auth import ROLES, admin_required, crear_usuario, validar_registro
from .db import get_db
from .incidencias import SIN_RESOLVER, apuntar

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


def repartir(incidencias, tecnico):
    """Pasa las incidencias a otro técnico, o las deja abiertas si no hay ninguno."""
    conexion = get_db()
    for incidencia in incidencias:
        if tecnico:
            conexion.execute(
                "UPDATE incidencias SET tecnico_id = %s WHERE id = %s", (tecnico["id"], incidencia["id"])
            )
            apuntar(incidencia["id"], f"asigna la incidencia a {tecnico['nombre']}")
        else:
            conexion.execute(
                "UPDATE incidencias SET tecnico_id = NULL, estado = 'abierta' WHERE id = %s",
                (incidencia["id"],),
            )
            apuntar(incidencia["id"], "deja la incidencia abierta y sin técnico")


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
    if rol != "tecnico" or activo == "no":
        incidencias = conexion.execute(
            f"SELECT i.id FROM incidencias i WHERE i.tecnico_id = %s AND {SIN_RESOLVER}", (usuario_id,)
        ).fetchall()
        tecnicos = conexion.execute(
            "SELECT id, nombre FROM usuarios WHERE rol = 'tecnico' AND activo AND id <> %s ORDER BY nombre",
            (usuario_id,),
        ).fetchall()
        if incidencias and "pasar_a" not in request.form:
            usuario = conexion.execute(
                "SELECT id, nombre FROM usuarios WHERE id = %s", (usuario_id,)
            ).fetchone()
            return render_template(
                "usuarios/repartir.html",
                usuario=usuario,
                total=len(incidencias),
                tecnicos=tecnicos,
                rol=rol,
                activo=activo,
            )
        if incidencias:
            elegibles = {str(tecnico["id"]): tecnico for tecnico in tecnicos}
            pasar_a = request.form["pasar_a"]
            if pasar_a and pasar_a not in elegibles:
                abort(400)
            repartir(incidencias, elegibles.get(pasar_a))

    usuario = conexion.execute(
        "UPDATE usuarios SET rol = %s, activo = %s, pendiente = FALSE WHERE id = %s RETURNING nombre",
        (rol, activo == "si", usuario_id),
    ).fetchone()
    if usuario is None:
        abort(404)
    conexion.commit()
    flash(f"Cuenta de {usuario['nombre']} actualizada.", "success")
    return redirect(url_for("usuarios.listado"))

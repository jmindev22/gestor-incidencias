from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .auth import login_required
from .db import get_db

bp = Blueprint("incidencias", __name__, url_prefix="/incidencias")

ESTADOS = {
    "abierta": "Abierta",
    "en_curso": "En curso",
    "resuelta": "Resuelta",
    "cerrada": "Cerrada",
}
NIVELES = {1: "Alto", 2: "Medio", 3: "Bajo"}
PRIORIDADES = {1: "Crítica", 2: "Alta", 3: "Media", 4: "Baja", 5: "Muy baja"}


@bp.app_context_processor
def textos():
    return {"estados": ESTADOS, "niveles": NIVELES, "prioridades": PRIORIDADES}


def obtener_incidencia(incidencia_id):
    incidencia = get_db().execute(
        """
        SELECT i.*, creador.nombre AS creador, tecnico.nombre AS tecnico
        FROM incidencias i
        JOIN usuarios creador ON creador.id = i.creada_por
        LEFT JOIN usuarios tecnico ON tecnico.id = i.tecnico_id
        WHERE i.id = %s
        """,
        (incidencia_id,),
    ).fetchone()
    if incidencia is None:
        abort(404)
    if g.usuario["rol"] != "tecnico" and incidencia["creada_por"] != g.usuario["id"]:
        abort(403)
    return incidencia


@bp.route("/")
@login_required
def listado():
    estado = request.args.get("estado")
    prioridad = request.args.get("prioridad", type=int)
    condiciones = []
    valores = []

    if g.usuario["rol"] != "tecnico":
        condiciones.append("i.creada_por = %s")
        valores.append(g.usuario["id"])
    if estado in ESTADOS:
        condiciones.append("i.estado = %s")
        valores.append(estado)
    if prioridad in PRIORIDADES:
        condiciones.append("i.prioridad = %s")
        valores.append(prioridad)

    consulta = """
        SELECT i.id, i.titulo, i.estado, i.prioridad, i.creada_en,
               creador.nombre AS creador, tecnico.nombre AS tecnico
        FROM incidencias i
        JOIN usuarios creador ON creador.id = i.creada_por
        LEFT JOIN usuarios tecnico ON tecnico.id = i.tecnico_id
    """
    if condiciones:
        consulta += " WHERE " + " AND ".join(condiciones)
    consulta += " ORDER BY i.prioridad, i.creada_en"

    incidencias = get_db().execute(consulta, valores).fetchall()
    return render_template(
        "incidencias/listado.html", incidencias=incidencias, estado=estado, prioridad=prioridad
    )


@bp.route("/nueva", methods=("GET", "POST"))
@login_required
def nueva():
    if request.method == "POST":
        titulo = request.form["titulo"].strip()
        descripcion = request.form["descripcion"].strip()
        impacto = request.form.get("impacto", type=int)
        urgencia = request.form.get("urgencia", type=int)

        if not titulo or not descripcion:
            flash("El título y la descripción son obligatorios.", "danger")
        elif impacto not in NIVELES or urgencia not in NIVELES:
            flash("Elige el impacto y la urgencia.", "danger")
        else:
            conexion = get_db()
            incidencia = conexion.execute(
                """
                INSERT INTO incidencias (titulo, descripcion, impacto, urgencia, creada_por)
                VALUES (%s, %s, %s, %s, %s) RETURNING id
                """,
                (titulo, descripcion, impacto, urgencia, g.usuario["id"]),
            ).fetchone()
            conexion.commit()
            flash("Incidencia creada.", "success")
            return redirect(url_for("incidencias.detalle", incidencia_id=incidencia["id"]))

    return render_template("incidencias/nueva.html")


@bp.route("/<int:incidencia_id>")
@login_required
def detalle(incidencia_id):
    return render_template("incidencias/detalle.html", incidencia=obtener_incidencia(incidencia_id))

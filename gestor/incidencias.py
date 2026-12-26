from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .auth import login_required, tecnico_required
from .db import get_db

bp = Blueprint("incidencias", __name__, url_prefix="/incidencias")

ESTADOS = {
    "abierta": "Abierta",
    "en_curso": "En curso",
    "resuelta": "Resuelta",
    "cerrada": "Cerrada",
}
COLORES = {
    "abierta": "primary",
    "en_curso": "warning",
    "resuelta": "success",
    "cerrada": "secondary",
}
IMPACTOS = {1: "Alto", 2: "Medio", 3: "Bajo"}
URGENCIAS = {1: "Alta", 2: "Media", 3: "Baja"}
PRIORIDADES = {1: "Crítica", 2: "Alta", 3: "Media", 4: "Baja", 5: "Muy baja"}


# Para llegar a cada estado: desde cuál se parte, quién puede hacerlo y el texto del botón.
CAMBIOS = {
    "en_curso": {"desde": "abierta", "quien": ("tecnico",), "boton": "Empezar"},
    "resuelta": {"desde": "en_curso", "quien": ("tecnico",), "boton": "Marcar como resuelta"},
    "cerrada": {"desde": "resuelta", "quien": ("creador", "tecnico"), "boton": "Confirmar y cerrar"},
    "abierta": {"desde": "resuelta", "quien": ("creador",), "boton": "Reabrir"},
}


@bp.app_context_processor
def textos():
    return {
        "estados": ESTADOS,
        "colores": COLORES,
        "impactos": IMPACTOS,
        "urgencias": URGENCIAS,
        "prioridades": PRIORIDADES,
    }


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


def cambios_posibles(incidencia):
    es_tecnico = g.usuario["rol"] == "tecnico"
    es_creador = incidencia["creada_por"] == g.usuario["id"]
    botones = {}
    for estado, cambio in CAMBIOS.items():
        permitido = (es_tecnico and "tecnico" in cambio["quien"]) or (
            es_creador and "creador" in cambio["quien"]
        )
        if cambio["desde"] == incidencia["estado"] and permitido:
            botones[estado] = cambio["boton"]
    return botones


def siguiente_paso(incidencia):
    estado = incidencia["estado"]
    if estado == "cerrada":
        return "La incidencia está cerrada. No queda nada pendiente."
    if estado == "resuelta":
        if incidencia["creada_por"] == g.usuario["id"]:
            return "Comprueba si está arreglado. Si es así, confirma el cierre; si no, reábrela."
        return f"Falta que {incidencia['creador']} confirme el cierre. Si no contesta, puedes cerrarla tú."

    if g.usuario["rol"] == "tecnico":
        if estado == "en_curso":
            return "Cuando esté arreglada, márcala como resuelta."
        if incidencia["tecnico_id"] is None:
            return "Asígnala a un técnico para poder empezarla."
        return f"Asignada a {incidencia['tecnico']}. Falta empezarla."

    if estado == "en_curso":
        return f"{incidencia['tecnico']} está trabajando en ella. Puedes añadir información en los comentarios."
    return "Está pendiente de que un técnico la empiece."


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
        elif impacto not in IMPACTOS or urgencia not in URGENCIAS:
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
    incidencia = obtener_incidencia(incidencia_id)
    conexion = get_db()
    comentarios = conexion.execute(
        """
        SELECT c.texto, c.creado_en, u.nombre AS autor, u.rol
        FROM comentarios c
        JOIN usuarios u ON u.id = c.usuario_id
        WHERE c.incidencia_id = %s
        ORDER BY c.creado_en
        """,
        (incidencia_id,),
    ).fetchall()
    tecnicos = conexion.execute(
        "SELECT id, nombre FROM usuarios WHERE rol = 'tecnico' ORDER BY nombre"
    ).fetchall()
    return render_template(
        "incidencias/detalle.html",
        incidencia=incidencia,
        comentarios=comentarios,
        tecnicos=tecnicos,
        cambios=cambios_posibles(incidencia),
        ayuda=siguiente_paso(incidencia),
    )


@bp.route("/<int:incidencia_id>/asignar", methods=("POST",))
@tecnico_required
def asignar(incidencia_id):
    incidencia = obtener_incidencia(incidencia_id)
    conexion = get_db()
    tecnico = conexion.execute(
        "SELECT id FROM usuarios WHERE id = %s AND rol = 'tecnico'",
        (request.form.get("tecnico_id", type=int),),
    ).fetchone()

    if incidencia["estado"] == "cerrada":
        flash("No se puede asignar una incidencia cerrada.", "danger")
    elif tecnico is None:
        flash("Elige un técnico.", "danger")
    else:
        conexion.execute(
            "UPDATE incidencias SET tecnico_id = %s WHERE id = %s", (tecnico["id"], incidencia_id)
        )
        conexion.commit()
        flash("Incidencia asignada.", "success")
    return redirect(url_for("incidencias.detalle", incidencia_id=incidencia_id))


@bp.route("/<int:incidencia_id>/prioridad", methods=("POST",))
@tecnico_required
def cambiar_prioridad(incidencia_id):
    incidencia = obtener_incidencia(incidencia_id)
    impacto = request.form.get("impacto", type=int)
    urgencia = request.form.get("urgencia", type=int)

    if incidencia["estado"] == "cerrada":
        flash("No se puede cambiar una incidencia cerrada.", "danger")
    elif impacto not in IMPACTOS or urgencia not in URGENCIAS:
        flash("Elige el impacto y la urgencia.", "danger")
    else:
        conexion = get_db()
        conexion.execute(
            "UPDATE incidencias SET impacto = %s, urgencia = %s WHERE id = %s",
            (impacto, urgencia, incidencia_id),
        )
        conexion.commit()
        flash("Prioridad actualizada.", "success")
    return redirect(url_for("incidencias.detalle", incidencia_id=incidencia_id))


@bp.route("/<int:incidencia_id>/estado", methods=("POST",))
@login_required
def cambiar_estado(incidencia_id):
    incidencia = obtener_incidencia(incidencia_id)
    estado = request.form["estado"]

    if estado not in cambios_posibles(incidencia):
        flash("No puedes hacer ese cambio de estado.", "danger")
    elif estado == "en_curso" and incidencia["tecnico_id"] is None:
        flash("Asigna un técnico antes de empezarla.", "danger")
    else:
        conexion = get_db()
        conexion.execute("UPDATE incidencias SET estado = %s WHERE id = %s", (estado, incidencia_id))
        if estado == "resuelta":
            conexion.execute("UPDATE incidencias SET resuelta_en = now() WHERE id = %s", (incidencia_id,))
        elif estado == "abierta":
            conexion.execute("UPDATE incidencias SET resuelta_en = NULL WHERE id = %s", (incidencia_id,))
        conexion.commit()
        flash(f"Estado cambiado a: {ESTADOS[estado].lower()}.", "success")
    return redirect(url_for("incidencias.detalle", incidencia_id=incidencia_id))


@bp.route("/<int:incidencia_id>/comentar", methods=("POST",))
@login_required
def comentar(incidencia_id):
    obtener_incidencia(incidencia_id)
    texto = request.form["texto"].strip()

    if not texto:
        flash("El comentario está vacío.", "danger")
    else:
        conexion = get_db()
        conexion.execute(
            "INSERT INTO comentarios (incidencia_id, usuario_id, texto) VALUES (%s, %s, %s)",
            (incidencia_id, g.usuario["id"], texto),
        )
        conexion.commit()
    return redirect(url_for("incidencias.detalle", incidencia_id=incidencia_id))

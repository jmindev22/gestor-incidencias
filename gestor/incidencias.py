from datetime import datetime, timezone

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .auth import login_required, soporte_required, tecnico_required
from .db import get_db
from .equipos import equipos_elegibles
from .listados import buscar, crear_csv, paginar

bp = Blueprint("incidencias", __name__, url_prefix="/incidencias")

POR_PAGINA = 20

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

# Horas para resolver una incidencia según su prioridad, de crítica a muy baja.
PLAZOS = [4, 8, 24, 72, 168]

# Fragmentos SQL que comparten el listado, el detalle y el panel.
LIMITE = f"i.creada_en + make_interval(hours => (ARRAY{PLAZOS})[i.prioridad])"
RETRASADA = f"COALESCE(i.resuelta_en, now()) > {LIMITE}"
SIN_RESOLVER = "i.estado IN ('abierta', 'en_curso')"

VISTAS = {
    "sin_resolver": "Sin resolver",
    "asignadas": "Asignadas a mí",
    "sin_tecnico": "Sin técnico",
    "retrasadas": "Con retraso",
}

# Columnas del listado: título y expresión SQL por la que se ordenan.
COLUMNAS = {
    "numero": ("N.º", "i.id"),
    "titulo": ("Título", "lower(i.titulo)"),
    "prioridad": ("Prioridad", "i.prioridad"),
    "estado": (
        "Estado",
        "array_position(ARRAY['abierta', 'en_curso', 'resuelta', 'cerrada'], i.estado)",
    ),
    "creador": ("Creada por", "lower(creador.nombre)"),
    "tecnico": ("Técnico", "lower(tecnico.nombre)"),
    "fecha": ("Fecha", "i.creada_en"),
    "limite": ("Límite", LIMITE),
}

# Texto que aparece en la línea temporal al llegar a cada estado.
ACCIONES = {
    "abierta": "vuelve a abrir la incidencia",
    "en_curso": "pone la incidencia en curso",
    "resuelta": "marca la incidencia como resuelta",
    "cerrada": "cierra la incidencia",
}


@bp.app_context_processor
def textos():
    return {
        "estados": ESTADOS,
        "colores": COLORES,
        "impactos": IMPACTOS,
        "urgencias": URGENCIAS,
        "prioridades": PRIORIDADES,
        "vistas": VISTAS,
    }


def obtener_incidencia(incidencia_id):
    incidencia = get_db().execute(
        f"""
        SELECT i.*, {LIMITE} AS limite, {RETRASADA} AS retrasada,
               creador.nombre AS creador, tecnico.nombre AS tecnico,
               e.codigo AS equipo, e.tipo AS equipo_tipo, e.marca AS equipo_marca,
               e.modelo AS equipo_modelo, e.usuario_id AS equipo_usuario_id
        FROM incidencias i
        JOIN usuarios creador ON creador.id = i.creada_por
        LEFT JOIN usuarios tecnico ON tecnico.id = i.tecnico_id
        LEFT JOIN equipos e ON e.id = i.equipo_id
        WHERE i.id = %s
        """,
        (incidencia_id,),
    ).fetchone()
    if incidencia is None:
        abort(404)
    if g.usuario["rol"] == "empleado" and incidencia["creada_por"] != g.usuario["id"]:
        abort(403)
    return incidencia


def puede_gestionar(incidencia):
    return g.usuario["rol"] == "admin" or (
        g.usuario["rol"] == "tecnico" and incidencia["tecnico_id"] == g.usuario["id"]
    )


def puede_responder(incidencia):
    return incidencia["estado"] == "resuelta" and incidencia["creada_por"] == g.usuario["id"]


def siguiente_paso(incidencia):
    estado = incidencia["estado"]
    if estado == "cerrada":
        return "La incidencia está cerrada. No queda nada pendiente."
    if puede_responder(incidencia):
        return "Comprueba si está arreglado. Si es así, confirma el cierre; si no, reábrela."
    if estado == "resuelta":
        return f"Falta que {incidencia['creador']} confirme el cierre."

    if incidencia["tecnico_id"] is None:
        if g.usuario["rol"] == "admin":
            return "Asígnala a un técnico para poder empezarla."
        if g.usuario["rol"] == "tecnico":
            return "Todavía no tiene técnico. Puedes quedártela."
        return "Está pendiente de que se le asigne un técnico."

    if incidencia["tecnico_id"] == g.usuario["id"]:
        if estado == "abierta":
            return "La tienes asignada. Ponla en curso cuando empieces."
        return "Cuando esté arreglada, márcala como resuelta."
    if estado == "abierta":
        return f"La tiene {incidencia['tecnico']}, que todavía no la ha empezado."
    return f"{incidencia['tecnico']} está trabajando en ella."


def apuntar(incidencia_id, accion):
    get_db().execute(
        "INSERT INTO historial (incidencia_id, usuario_id, accion) VALUES (%s, %s, %s)",
        (incidencia_id, g.usuario["id"], accion),
    )


def tecnicos_elegibles(incidencia):
    """Técnicos activos y, si ya no lo está, el que tiene ahora la incidencia."""
    return get_db().execute(
        """
        SELECT id, nombre, activo FROM usuarios
        WHERE (rol = 'tecnico' AND activo) OR id = %s
        ORDER BY nombre
        """,
        (incidencia["tecnico_id"],),
    ).fetchall()


def consulta_listado():
    """Monta la consulta con la búsqueda, los filtros y el orden de la dirección."""
    texto = request.args.get("buscar", "").strip()
    estado = request.args.get("estado")
    prioridad = request.args.get("prioridad", type=int)
    mostrar = request.args.get("mostrar")
    orden = request.args.get("orden")
    if orden not in COLUMNAS:
        orden = "prioridad"
    sentido = "desc" if request.args.get("sentido") == "desc" else "asc"
    condiciones = []
    valores = []

    if g.usuario["rol"] == "empleado":
        condiciones.append("i.creada_por = %s")
        valores.append(g.usuario["id"])
    if texto:
        condicion, valor = buscar("i.titulo, i.descripcion", texto)
        condiciones.append(f"({condicion} OR i.id::text = %s)")
        valores += [valor, texto]
    if estado in ESTADOS:
        condiciones.append("i.estado = %s")
        valores.append(estado)
    if prioridad in PRIORIDADES:
        condiciones.append("i.prioridad = %s")
        valores.append(prioridad)
    if mostrar in VISTAS:
        condiciones.append(SIN_RESOLVER)
    if mostrar == "asignadas":
        condiciones.append("i.tecnico_id = %s")
        valores.append(g.usuario["id"])
    elif mostrar == "sin_tecnico":
        condiciones.append("i.tecnico_id IS NULL")
    elif mostrar == "retrasadas":
        condiciones.append(RETRASADA)

    consulta = f"""
        SELECT i.*, {LIMITE} AS limite, {RETRASADA} AS retrasada,
               creador.nombre AS creador, tecnico.nombre AS tecnico, e.codigo AS equipo
        FROM incidencias i
        JOIN usuarios creador ON creador.id = i.creada_por
        LEFT JOIN usuarios tecnico ON tecnico.id = i.tecnico_id
        LEFT JOIN equipos e ON e.id = i.equipo_id
    """
    if condiciones:
        consulta += " WHERE " + " AND ".join(condiciones)
    expresion = COLUMNAS[orden][1]
    consulta += f" ORDER BY {expresion} {sentido} NULLS LAST, i.creada_en, i.id"

    filtros = {
        "buscar": texto or None,
        "estado": estado or None,
        "prioridad": prioridad,
        "mostrar": mostrar or None,
        "orden": orden,
        "sentido": sentido,
    }
    return consulta, valores, filtros


@bp.route("/")
@login_required
def listado():
    consulta, valores, filtros = consulta_listado()
    incidencias, pagina = paginar(consulta, valores, POR_PAGINA)
    return render_template(
        "incidencias/listado.html",
        incidencias=incidencias,
        columnas=COLUMNAS,
        filtros=filtros,
        pagina=pagina,
    )


@bp.route("/exportar")
@soporte_required
def exportar():
    consulta, valores, _ = consulta_listado()
    incidencias = get_db().execute(consulta, valores).fetchall()
    cabecera = [
        "N.º", "Título", "Descripción", "Prioridad", "Estado",
        "Creada por", "Técnico", "Equipo", "Fecha", "Límite", "Resuelta",
    ]
    filas = [
        (
            incidencia["id"],
            incidencia["titulo"],
            incidencia["descripcion"],
            PRIORIDADES[incidencia["prioridad"]],
            ESTADOS[incidencia["estado"]],
            incidencia["creador"],
            incidencia["tecnico"],
            incidencia["equipo"],
            incidencia["creada_en"].strftime("%d/%m/%Y %H:%M"),
            incidencia["limite"].strftime("%d/%m/%Y %H:%M"),
            incidencia["resuelta_en"] and incidencia["resuelta_en"].strftime("%d/%m/%Y %H:%M"),
        )
        for incidencia in incidencias
    ]
    return crear_csv("incidencias.csv", cabecera, filas)


def crear_incidencia(titulo, descripcion, impacto, urgencia, equipo_id):
    """Guarda la incidencia y devuelve su id y un mensaje de error."""
    titulo = titulo.strip()
    descripcion = descripcion.strip()
    if not titulo or not descripcion:
        return None, "El título y la descripción son obligatorios."
    if impacto not in IMPACTOS or urgencia not in URGENCIAS:
        return None, "Elige el impacto y la urgencia."
    if equipo_id is not None and equipo_id not in [equipo["id"] for equipo in equipos_elegibles()]:
        return None, "No puedes elegir ese equipo."

    conexion = get_db()
    incidencia = conexion.execute(
        """
        INSERT INTO incidencias (titulo, descripcion, impacto, urgencia, creada_por, equipo_id)
        VALUES (%s, %s, %s, %s, %s, %s) RETURNING id
        """,
        (titulo, descripcion, impacto, urgencia, g.usuario["id"], equipo_id),
    ).fetchone()
    apuntar(incidencia["id"], "crea la incidencia")
    conexion.commit()
    return incidencia["id"], None


@bp.route("/nueva", methods=("GET", "POST"))
@login_required
def nueva():
    equipo_id = request.values.get("equipo_id", type=int)
    if request.method == "POST":
        incidencia_id, error = crear_incidencia(
            request.form["titulo"],
            request.form["descripcion"],
            request.form.get("impacto", type=int),
            request.form.get("urgencia", type=int),
            equipo_id,
        )
        if error is None:
            flash("Incidencia creada.", "success")
            return redirect(url_for("incidencias.detalle", incidencia_id=incidencia_id))
        flash(error, "danger")

    return render_template("incidencias/nueva.html", equipos=equipos_elegibles(), equipo_id=equipo_id)


@bp.route("/<int:incidencia_id>")
@login_required
def detalle(incidencia_id):
    incidencia = obtener_incidencia(incidencia_id)
    conexion = get_db()
    linea_temporal = conexion.execute(
        """
        SELECT u.nombre AS autor, h.accion, NULL AS comentario, h.creado_en, h.id
        FROM historial h
        JOIN usuarios u ON u.id = h.usuario_id
        WHERE h.incidencia_id = %s
        UNION ALL
        SELECT u.nombre, 'comenta la incidencia', c.texto, c.creado_en, c.id
        FROM comentarios c
        JOIN usuarios u ON u.id = c.usuario_id
        WHERE c.incidencia_id = %s
        ORDER BY creado_en, id
        """,
        (incidencia_id, incidencia_id),
    ).fetchall()
    return render_template(
        "incidencias/detalle.html",
        incidencia=incidencia,
        linea_temporal=linea_temporal,
        tecnicos=tecnicos_elegibles(incidencia),
        ayuda=siguiente_paso(incidencia),
        puede_gestionar=puede_gestionar(incidencia),
        puede_responder=puede_responder(incidencia),
    )


@bp.route("/<int:incidencia_id>/gestionar", methods=("POST",))
@login_required
def gestionar(incidencia_id):
    incidencia = obtener_incidencia(incidencia_id)
    if not puede_gestionar(incidencia):
        abort(403)

    conexion = get_db()
    estado = request.form.get("estado")
    impacto = request.form.get("impacto", type=int)
    urgencia = request.form.get("urgencia", type=int)
    tecnico = None
    if request.form.get("tecnico_id"):
        elegibles = {str(usuario["id"]): usuario for usuario in tecnicos_elegibles(incidencia)}
        tecnico = elegibles.get(request.form["tecnico_id"])
        if tecnico is None:
            abort(400)
    if estado not in ESTADOS or impacto not in IMPACTOS or urgencia not in URGENCIAS:
        abort(400)

    if estado == "en_curso" and tecnico is None:
        flash("Asigna un técnico para ponerla en curso.", "danger")
        return redirect(url_for("incidencias.detalle", incidencia_id=incidencia_id))

    tecnico_id = tecnico["id"] if tecnico else None
    acciones = []
    if (impacto, urgencia) != (incidencia["impacto"], incidencia["urgencia"]):
        acciones.append(
            f"cambia la prioridad: impacto {IMPACTOS[impacto].lower()}, urgencia {URGENCIAS[urgencia].lower()}"
        )
    if estado != incidencia["estado"]:
        acciones.append(ACCIONES[estado])
    if tecnico_id != incidencia["tecnico_id"]:
        if tecnico:
            acciones.append(f"asigna la incidencia a {tecnico['nombre']}")
        else:
            acciones.append("deja la incidencia sin técnico")

    if acciones:
        resuelta_en = None
        if estado in ("resuelta", "cerrada"):
            resuelta_en = incidencia["resuelta_en"] or datetime.now(timezone.utc)
        conexion.execute(
            """
            UPDATE incidencias
            SET estado = %s, tecnico_id = %s, impacto = %s, urgencia = %s, resuelta_en = %s
            WHERE id = %s
            """,
            (estado, tecnico_id, impacto, urgencia, resuelta_en, incidencia_id),
        )
        for accion in acciones:
            apuntar(incidencia_id, accion)
        conexion.commit()
        flash("Cambios guardados.", "success")
    else:
        flash("No has cambiado nada.", "info")
    return redirect(url_for("incidencias.detalle", incidencia_id=incidencia_id))


@bp.route("/<int:incidencia_id>/quedarmela", methods=("POST",))
@tecnico_required
def quedarmela(incidencia_id):
    incidencia = obtener_incidencia(incidencia_id)
    if incidencia["tecnico_id"] is not None:
        flash("La incidencia ya tiene técnico.", "danger")
    else:
        conexion = get_db()
        conexion.execute(
            "UPDATE incidencias SET tecnico_id = %s WHERE id = %s", (g.usuario["id"], incidencia_id)
        )
        apuntar(incidencia_id, "se queda la incidencia")
        conexion.commit()
        flash("La incidencia es tuya.", "success")
    return redirect(url_for("incidencias.detalle", incidencia_id=incidencia_id))


@bp.route("/<int:incidencia_id>/responder", methods=("POST",))
@login_required
def responder(incidencia_id):
    """Quien creó la incidencia confirma que está resuelta o la reabre."""
    incidencia = obtener_incidencia(incidencia_id)
    if not puede_responder(incidencia):
        abort(403)

    conexion = get_db()
    if request.form.get("respuesta") == "cerrar":
        conexion.execute("UPDATE incidencias SET estado = 'cerrada' WHERE id = %s", (incidencia_id,))
        apuntar(incidencia_id, "confirma que está resuelta y cierra la incidencia")
        flash("Incidencia cerrada.", "success")
    else:
        conexion.execute(
            "UPDATE incidencias SET estado = 'abierta', resuelta_en = NULL WHERE id = %s",
            (incidencia_id,),
        )
        apuntar(incidencia_id, ACCIONES["abierta"])
        flash("Incidencia abierta de nuevo.", "success")
    conexion.commit()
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

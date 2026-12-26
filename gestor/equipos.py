import click
import psycopg
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from flask.cli import with_appcontext

from .auth import login_required, soporte_required
from .db import get_db

bp = Blueprint("equipos", __name__, url_prefix="/equipos")

# Nombre de cada tipo y su icono de Bootstrap Icons.
TIPOS = {
    "portatil": ("Portátil", "laptop"),
    "sobremesa": ("Sobremesa", "pc-display"),
    "monitor": ("Monitor", "display"),
    "impresora": ("Impresora", "printer"),
    "movil": ("Móvil", "phone"),
    "router": ("Router", "router"),
    "switch": ("Switch", "hdd-network"),
    "servidor": ("Servidor", "hdd-rack"),
    "otro": ("Otro", "box-seam"),
}
ESTADOS = {
    "disponible": "Disponible",
    "asignado": "Asignado",
    "comun": "En uso común",
    "en_reparacion": "En reparación",
    "retirado": "Retirado",
}
COLORES = {
    "disponible": "success",
    "asignado": "primary",
    "comun": "info",
    "en_reparacion": "warning",
    "retirado": "secondary",
}

EJEMPLOS = [
    ("POR-001", "portatil", "Lenovo", "ThinkPad E14", "asignado", "", "empleado"),
    ("POR-002", "portatil", "HP", "ProBook 450", "disponible", "Almacén", None),
    ("POR-003", "portatil", "Dell", "Latitude 5420", "en_reparacion", "Taller", None),
    ("SOB-001", "sobremesa", "Dell", "OptiPlex 7010", "asignado", "", "tecnico"),
    ("MON-001", "monitor", "LG", "24MP400", "asignado", "", "empleado"),
    ("MON-002", "monitor", "Samsung", "S24", "retirado", "Almacén", None),
    ("IMP-001", "impresora", "HP", "LaserJet Pro M404", "comun", "Recepción", None),
    ("IMP-002", "impresora", "Brother", "HL-L2350DW", "comun", "Administración", None),
    ("MOV-001", "movil", "Samsung", "Galaxy A54", "asignado", "", "empleado"),
    ("ROU-001", "router", "MikroTik", "hEX", "comun", "Sala técnica", None),
    ("SWI-001", "switch", "TP-Link", "TL-SG108", "comun", "Sala técnica", None),
    ("SER-001", "servidor", "Dell", "PowerEdge T150", "comun", "Sala técnica", None),
]


@bp.app_context_processor
def textos():
    return {"tipos_equipo": TIPOS, "estados_equipo": ESTADOS, "colores_equipo": COLORES}


def obtener_equipo(equipo_id):
    equipo = get_db().execute(
        """
        SELECT e.*, u.nombre AS usuario
        FROM equipos e
        LEFT JOIN usuarios u ON u.id = e.usuario_id
        WHERE e.id = %s
        """,
        (equipo_id,),
    ).fetchone()
    if equipo is None:
        abort(404)
    if g.usuario["rol"] == "empleado" and equipo["usuario_id"] != g.usuario["id"]:
        abort(403)
    return equipo


def equipos_elegibles():
    """Equipos que el usuario puede indicar al abrir una incidencia."""
    consulta = "SELECT id, codigo, tipo, marca, modelo, ubicacion FROM equipos WHERE estado <> 'retirado'"
    valores = []
    if g.usuario["rol"] == "empleado":
        consulta += " AND (usuario_id = %s OR estado = 'comun')"
        valores.append(g.usuario["id"])
    return get_db().execute(consulta + " ORDER BY codigo", valores).fetchall()


@bp.route("/")
@login_required
def listado():
    tipo = request.args.get("tipo")
    estado = request.args.get("estado")
    condiciones = []
    valores = []

    if g.usuario["rol"] == "empleado":
        condiciones.append("e.usuario_id = %s")
        valores.append(g.usuario["id"])
    if tipo in TIPOS:
        condiciones.append("e.tipo = %s")
        valores.append(tipo)
    if estado in ESTADOS:
        condiciones.append("e.estado = %s")
        valores.append(estado)

    consulta = """
        SELECT e.*, u.nombre AS usuario
        FROM equipos e
        LEFT JOIN usuarios u ON u.id = e.usuario_id
    """
    if condiciones:
        consulta += " WHERE " + " AND ".join(condiciones)
    equipos = get_db().execute(consulta + " ORDER BY e.codigo", valores).fetchall()
    return render_template("equipos/listado.html", equipos=equipos, tipo=tipo, estado=estado)


@bp.route("/<int:equipo_id>")
@login_required
def detalle(equipo_id):
    equipo = obtener_equipo(equipo_id)
    consulta = "SELECT id, titulo, estado, creada_en FROM incidencias WHERE equipo_id = %s"
    valores = [equipo_id]
    if g.usuario["rol"] == "empleado":
        consulta += " AND creada_por = %s"
        valores.append(g.usuario["id"])
    incidencias = get_db().execute(consulta + " ORDER BY creada_en DESC", valores).fetchall()
    return render_template("equipos/detalle.html", equipo=equipo, incidencias=incidencias)


def leer_formulario():
    datos = {
        "codigo": request.form["codigo"].strip().upper(),
        "tipo": request.form.get("tipo"),
        "marca": request.form["marca"].strip(),
        "modelo": request.form["modelo"].strip(),
        "numero_serie": request.form["numero_serie"].strip() or None,
        "estado": request.form.get("estado"),
        "ubicacion": request.form["ubicacion"].strip(),
        "usuario_id": request.form.get("usuario_id", type=int),
    }
    error = None
    if not datos["codigo"] or not datos["marca"] or not datos["modelo"]:
        error = "El código, la marca y el modelo son obligatorios."
    elif datos["tipo"] not in TIPOS or datos["estado"] not in ESTADOS:
        error = "Elige el tipo y el estado."
    elif datos["estado"] == "asignado" and datos["usuario_id"] is None:
        error = "Elige a quién se asigna el equipo."
    elif datos["estado"] not in ("asignado", "en_reparacion") and datos["usuario_id"] is not None:
        error = f"Un equipo con estado «{ESTADOS[datos['estado']]}» no puede tener usuario."
    return datos, error


def guardar(consulta, valores):
    """Ejecuta la consulta y devuelve el id del equipo y un mensaje de error."""
    conexion = get_db()
    try:
        equipo = conexion.execute(consulta, valores).fetchone()
        conexion.commit()
        return equipo["id"], None
    except psycopg.errors.UniqueViolation:
        error = "Ya existe un equipo con ese código o número de serie."
    except psycopg.errors.ForeignKeyViolation:
        error = "El usuario elegido no existe."
    conexion.rollback()
    return None, error


def mostrar_formulario(titulo, datos):
    usuarios = get_db().execute("SELECT id, nombre FROM usuarios ORDER BY nombre").fetchall()
    return render_template("equipos/formulario.html", titulo=titulo, datos=datos, usuarios=usuarios)


@bp.route("/nuevo", methods=("GET", "POST"))
@soporte_required
def nuevo():
    datos = {}
    if request.method == "POST":
        datos, error = leer_formulario()
        if error is None:
            equipo_id, error = guardar(
                """
                INSERT INTO equipos (codigo, tipo, marca, modelo, numero_serie, estado, ubicacion, usuario_id)
                VALUES (%(codigo)s, %(tipo)s, %(marca)s, %(modelo)s, %(numero_serie)s,
                        %(estado)s, %(ubicacion)s, %(usuario_id)s)
                RETURNING id
                """,
                datos,
            )
        if error is None:
            flash("Equipo creado.", "success")
            return redirect(url_for("equipos.detalle", equipo_id=equipo_id))
        flash(error, "danger")
    return mostrar_formulario("Nuevo equipo", datos)


@bp.route("/<int:equipo_id>/editar", methods=("GET", "POST"))
@soporte_required
def editar(equipo_id):
    datos = obtener_equipo(equipo_id)
    titulo = f"Editar {datos['codigo']}"
    if request.method == "POST":
        datos, error = leer_formulario()
        if error is None:
            _, error = guardar(
                """
                UPDATE equipos
                SET codigo = %(codigo)s, tipo = %(tipo)s, marca = %(marca)s, modelo = %(modelo)s,
                    numero_serie = %(numero_serie)s, estado = %(estado)s, ubicacion = %(ubicacion)s,
                    usuario_id = %(usuario_id)s
                WHERE id = %(id)s
                RETURNING id
                """,
                datos | {"id": equipo_id},
            )
        if error is None:
            flash("Cambios guardados.", "success")
            return redirect(url_for("equipos.detalle", equipo_id=equipo_id))
        flash(error, "danger")
    return mostrar_formulario(titulo, datos)


@click.command("cargar-ejemplos")
@with_appcontext
def cargar_ejemplos():
    """Añade equipos de ejemplo al inventario."""
    conexion = get_db()
    creados = 0
    for codigo, tipo, marca, modelo, estado, ubicacion, rol in EJEMPLOS:
        usuario_id = None
        if rol:
            usuario = conexion.execute(
                "SELECT id FROM usuarios WHERE rol = %s ORDER BY id LIMIT 1", (rol,)
            ).fetchone()
            if usuario:
                usuario_id = usuario["id"]
            else:
                estado = "disponible"
        creados += conexion.execute(
            """
            INSERT INTO equipos (codigo, tipo, marca, modelo, numero_serie, estado, ubicacion, usuario_id)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT DO NOTHING
            """,
            (codigo, tipo, marca, modelo, f"EJEMPLO-{codigo}", estado, ubicacion, usuario_id),
        ).rowcount
    conexion.commit()
    click.echo(f"Equipos de ejemplo añadidos: {creados}")

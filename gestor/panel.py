from flask import g, render_template

from .auth import login_required
from .db import get_db
from .incidencias import LIMITE, RETRASADA, SIN_RESOLVER


@login_required
def inicio():
    conexion = get_db()
    rol = g.usuario["rol"]
    yo = g.usuario["id"]

    # Cada rol cuenta y ve solo las incidencias que le interesan.
    visibles = "i.creada_por = %(yo)s" if rol == "empleado" else "TRUE"
    totales = conexion.execute(
        f"""
        SELECT count(*) FILTER (WHERE i.estado = 'abierta') AS abiertas,
               count(*) FILTER (WHERE i.estado = 'en_curso') AS en_curso,
               count(*) FILTER (WHERE i.estado = 'resuelta') AS resueltas,
               count(*) FILTER (WHERE i.estado = 'cerrada') AS cerradas,
               count(*) FILTER (WHERE {SIN_RESOLVER}) AS sin_resolver,
               count(*) FILTER (WHERE {SIN_RESOLVER} AND i.tecnico_id = %(yo)s) AS asignadas,
               count(*) FILTER (WHERE {SIN_RESOLVER} AND i.tecnico_id IS NULL) AS sin_tecnico,
               count(*) FILTER (WHERE {SIN_RESOLVER} AND {RETRASADA}) AS retrasadas
        FROM incidencias i
        WHERE {visibles}
        """,
        {"yo": yo},
    ).fetchone()

    if rol == "tecnico":
        visibles = "(i.tecnico_id = %(yo)s OR i.tecnico_id IS NULL)"
    urgentes = conexion.execute(
        f"""
        SELECT i.id, i.titulo, i.prioridad, {LIMITE} AS limite, {RETRASADA} AS retrasada,
               tecnico.nombre AS tecnico
        FROM incidencias i
        LEFT JOIN usuarios tecnico ON tecnico.id = i.tecnico_id
        WHERE {SIN_RESOLVER} AND {visibles}
        ORDER BY limite, i.id
        LIMIT 5
        """,
        {"yo": yo},
    ).fetchall()

    carga = []
    if rol == "admin":
        carga = conexion.execute(
            f"""
            SELECT u.nombre, count(i.id) AS total
            FROM usuarios u
            LEFT JOIN incidencias i ON i.tecnico_id = u.id AND {SIN_RESOLVER}
            WHERE u.rol = 'tecnico' AND u.activo
            GROUP BY u.id
            ORDER BY total DESC, u.nombre
            """
        ).fetchall()

    return render_template("inicio.html", totales=totales, urgentes=urgentes, carga=carga)

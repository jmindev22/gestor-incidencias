"""Búsqueda, páginas y exportación que comparten los listados."""

import csv
import io
from math import ceil

from flask import Response, request

from .db import get_db


def sin_tildes(texto):
    return texto.lower().translate(str.maketrans("áéíóúü", "aeiouu"))


def buscar(campos, texto):
    """Condición SQL que busca el texto en varios campos, sin distinguir tildes ni mayúsculas."""
    condicion = f"strpos(translate(lower(concat_ws(' ', {campos})), 'áéíóúü', 'aeiouu'), %s) > 0"
    return condicion, sin_tildes(texto)


def paginar(consulta, valores, por_pagina):
    conexion = get_db()
    total = conexion.execute(f"SELECT count(*) AS total FROM ({consulta}) AS listado", valores).fetchone()["total"]
    paginas = max(ceil(total / por_pagina), 1)
    pagina = min(max(request.args.get("pagina", 1, type=int), 1), paginas)
    filas = conexion.execute(
        consulta + " LIMIT %s OFFSET %s", [*valores, por_pagina, (pagina - 1) * por_pagina]
    ).fetchall()
    return filas, {"actual": pagina, "ultima": paginas, "total": total}


def celda_segura(valor):
    """Evita que Excel ejecute como fórmula un texto escrito por un usuario."""
    texto = "" if valor is None else str(valor)
    if texto.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + texto
    return texto


def crear_csv(nombre, cabecera, filas):
    archivo = io.StringIO()
    escritor = csv.writer(archivo, delimiter=";")
    escritor.writerow(cabecera)
    for fila in filas:
        escritor.writerow([celda_segura(valor) for valor in fila])
    # Excel necesita la marca de utf-8-sig para reconocer las tildes.
    return Response(
        archivo.getvalue().encode("utf-8-sig"),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={nombre}"},
    )

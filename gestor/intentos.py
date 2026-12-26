from datetime import timedelta

from flask import request

from .db import get_db

MAXIMO = 5
ESPERA = {"login": timedelta(minutes=15), "registro": timedelta(hours=1)}


def demasiados(tipo, email=""):
    total = get_db().execute(
        """
        SELECT count(*) AS total FROM intentos
        WHERE tipo = %s AND ip = %s AND email = %s AND creado_en > now() - %s
        """,
        (tipo, request.remote_addr, email, ESPERA[tipo]),
    ).fetchone()["total"]
    return total >= MAXIMO


def apuntar(tipo, email=""):
    conexion = get_db()
    conexion.execute("DELETE FROM intentos WHERE creado_en < now() - interval '1 day'")
    conexion.execute(
        "INSERT INTO intentos (tipo, ip, email) VALUES (%s, %s, %s)", (tipo, request.remote_addr, email)
    )
    conexion.commit()


def olvidar(tipo, email):
    conexion = get_db()
    conexion.execute(
        "DELETE FROM intentos WHERE tipo = %s AND ip = %s AND email = %s", (tipo, request.remote_addr, email)
    )
    conexion.commit()

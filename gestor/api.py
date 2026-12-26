from flask import Blueprint, abort, g, request, url_for
from werkzeug.exceptions import HTTPException

from . import equipos, incidencias
from .cuenta import hash_token
from .db import get_db
from .listados import paginar

bp = Blueprint("api", __name__, url_prefix="/api")


# Mensajes para los errores que no indican uno propio.
ERRORES = {
    400: "El JSON no es válido.",
    403: "No tienes permiso.",
    404: "No existe.",
    415: "Envía los datos como application/json.",
}


@bp.errorhandler(HTTPException)
def devolver_error(error):
    mensaje = error.description
    if mensaje == type(error).description:
        mensaje = ERRORES.get(error.code, mensaje)
    return {"error": mensaje}, error.code


@bp.before_request
def comprobar_token():
    """La API solo acepta el token; la sesión de la web no sirve."""
    g.usuario = None
    tipo, _, token = request.headers.get("Authorization", "").partition(" ")
    if tipo.lower() == "bearer" and token:
        conexion = get_db()
        g.usuario = conexion.execute(
            """
            UPDATE tokens t SET usado_en = now()
            FROM usuarios u
            WHERE u.id = t.usuario_id AND t.token_hash = %s AND u.activo AND NOT u.cambiar_password
            RETURNING u.id, u.nombre, u.rol
            """,
            (hash_token(token),),
        ).fetchone()
        conexion.commit()
    if g.usuario is None:
        abort(401, "Falta un token válido en la cabecera Authorization.")


def fecha(valor):
    return valor.isoformat(timespec="seconds") if valor else None


def incidencia_a_json(incidencia):
    return {
        "id": incidencia["id"],
        "titulo": incidencia["titulo"],
        "descripcion": incidencia["descripcion"],
        "estado": incidencia["estado"],
        "impacto": incidencia["impacto"],
        "urgencia": incidencia["urgencia"],
        "prioridad": incidencia["prioridad"],
        "creada_por": incidencia["creador"],
        "tecnico": incidencia["tecnico"],
        "equipo": incidencia["equipo"],
        "creada_en": fecha(incidencia["creada_en"]),
        "limite": fecha(incidencia["limite"]),
        "resuelta_en": fecha(incidencia["resuelta_en"]),
        "retrasada": incidencia["retrasada"],
    }


def equipo_a_json(equipo):
    campos = ("id", "codigo", "tipo", "marca", "modelo", "numero_serie", "estado", "ubicacion", "usuario")
    return {campo: equipo[campo] for campo in campos}


@bp.route("/incidencias")
def listar_incidencias():
    consulta, valores, _ = incidencias.consulta_listado()
    filas, pagina = paginar(consulta, valores, incidencias.POR_PAGINA)
    return {"incidencias": [incidencia_a_json(fila) for fila in filas], "pagina": pagina}


@bp.route("/incidencias/<int:incidencia_id>")
def ver_incidencia(incidencia_id):
    return incidencia_a_json(incidencias.obtener_incidencia(incidencia_id))


@bp.route("/incidencias", methods=("POST",))
def crear_incidencia():
    datos = request.get_json()
    if not isinstance(datos, dict):
        abort(400, "Envía un objeto JSON.")

    titulo, descripcion = datos.get("titulo"), datos.get("descripcion")
    if not isinstance(titulo, str) or not isinstance(descripcion, str):
        abort(400, "El título y la descripción son obligatorios y deben ser texto.")
    for campo in ("impacto", "urgencia", "equipo_id"):
        if datos.get(campo) is not None and type(datos[campo]) is not int:
            abort(400, f"El campo {campo} debe ser un número entero.")

    incidencia_id, error = incidencias.crear_incidencia(
        titulo, descripcion, datos.get("impacto"), datos.get("urgencia"), datos.get("equipo_id")
    )
    if error:
        abort(400, error)
    direccion = url_for("api.ver_incidencia", incidencia_id=incidencia_id)
    return ver_incidencia(incidencia_id), 201, {"Location": direccion}


@bp.route("/equipos")
def listar_equipos():
    consulta, valores, _ = equipos.consulta_listado()
    filas, pagina = paginar(consulta, valores, equipos.POR_PAGINA)
    return {"equipos": [equipo_a_json(fila) for fila in filas], "pagina": pagina}


@bp.route("/equipos/<int:equipo_id>")
def ver_equipo(equipo_id):
    return equipo_a_json(equipos.obtener_equipo(equipo_id))

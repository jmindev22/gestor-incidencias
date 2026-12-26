import pytest

from gestor.db import get_db

DATOS = {"titulo": "No imprime", "descripcion": "La impresora no responde", "impacto": 2, "urgencia": 1}


def crear_incidencia(cliente, **cambios):
    respuesta = cliente.post("/incidencias/nueva", data=DATOS | cambios)
    return respuesta.location


def test_crear_incidencia(empleado):
    url = crear_incidencia(empleado)
    pagina = empleado.get(url).text
    assert "No imprime" in pagina
    assert "Abierta" in pagina
    assert "Alta" in pagina
    assert "impacto medio, urgencia alta" in pagina
    assert "Sin asignar" in pagina


@pytest.mark.parametrize(
    "cambios, mensaje",
    [
        ({"titulo": "  "}, "son obligatorios"),
        ({"impacto": 7}, "Elige el impacto y la urgencia"),
        ({"urgencia": ""}, "Elige el impacto y la urgencia"),
    ],
)
def test_crear_incidencia_no_valida(empleado, cambios, mensaje):
    respuesta = empleado.post("/incidencias/nueva", data=DATOS | cambios)
    assert mensaje in respuesta.text
    assert "No hay incidencias" in empleado.get("/incidencias/").text


def test_un_empleado_no_ve_las_incidencias_de_otros(empleado, tecnico):
    url = crear_incidencia(tecnico, titulo="Servidor caído")
    assert "Servidor caído" not in empleado.get("/incidencias/").text
    assert empleado.get(url).status_code == 403


def test_un_tecnico_ve_todas(empleado, tecnico):
    url = crear_incidencia(empleado)
    assert "No imprime" in tecnico.get("/incidencias/").text
    assert tecnico.get(url).status_code == 200


def test_incidencia_inexistente(empleado):
    assert empleado.get("/incidencias/999").status_code == 404


def test_filtros(tecnico):
    crear_incidencia(tecnico, titulo="Servidor caído", impacto=1, urgencia=1)
    crear_incidencia(tecnico, titulo="Cambiar ratón", impacto=3, urgencia=3)

    pagina = tecnico.get("/incidencias/?prioridad=1").text
    assert "Servidor caído" in pagina
    assert "Cambiar ratón" not in pagina
    assert "No hay incidencias" in tecnico.get("/incidencias/?estado=cerrada").text


def test_las_mas_prioritarias_salen_primero(tecnico):
    crear_incidencia(tecnico, titulo="Cambiar ratón", impacto=3, urgencia=3)
    crear_incidencia(tecnico, titulo="Servidor caído", impacto=1, urgencia=1)
    pagina = tecnico.get("/incidencias/").text
    assert pagina.index("Servidor caído") < pagina.index("Cambiar ratón")


def test_ordenar_por_cualquier_columna(app, empleado, tecnico):
    primera = crear_incidencia(empleado, titulo="Ratón roto", impacto=1, urgencia=1)
    segunda = crear_incidencia(tecnico, titulo="avería en el router", impacto=3, urgencia=3)
    tecnico.post(f"{primera}/quedarmela")
    gestionar(tecnico, primera, estado="cerrada", tecnico_id=id_de_usuario(app, "Marta"))

    def sale_antes(url, otra, orden):
        pagina = tecnico.get(f"/incidencias/?{orden}").text
        return pagina.index(f'href="{url}"') < pagina.index(f'href="{otra}"')

    assert sale_antes(primera, segunda, "orden=numero")
    assert sale_antes(primera, segunda, "orden=prioridad")
    assert sale_antes(primera, segunda, "orden=fecha")
    assert sale_antes(primera, segunda, "orden=creador")
    assert sale_antes(segunda, primera, "orden=titulo")
    assert sale_antes(segunda, primera, "orden=estado")
    assert sale_antes(segunda, primera, "orden=fecha&sentido=desc")
    assert sale_antes(primera, segunda, "orden=tecnico")
    assert sale_antes(primera, segunda, "orden=tecnico&sentido=desc")
    assert sale_antes(primera, segunda, "orden=inventado")


def id_de_usuario(app, nombre):
    with app.app_context():
        return get_db().execute("SELECT id FROM usuarios WHERE nombre = %s", (nombre,)).fetchone()["id"]


def gestionar(cliente, url, **cambios):
    datos = {"estado": "abierta", "impacto": 2, "urgencia": 1, "tecnico_id": ""}
    return cliente.post(f"{url}/gestionar", data=datos | cambios, follow_redirects=True)


def test_el_admin_asigna_pero_no_recibe_incidencias(app, empleado, tecnico, admin):
    url = crear_incidencia(empleado)
    assert gestionar(admin, url, tecnico_id=id_de_usuario(app, "Elena")).status_code == 400
    assert "asigna la incidencia a Marta" in gestionar(admin, url, tecnico_id=id_de_usuario(app, "Marta")).text
    assert ">Elena</option>" not in admin.get(url).text


def test_solo_gestionan_el_tecnico_asignado_y_el_admin(empleado, tecnico, otro_tecnico):
    url = crear_incidencia(empleado)
    assert gestionar(tecnico, url).status_code == 403

    tecnico.post(f"{url}/quedarmela")
    assert "Guardar cambios" in tecnico.get(url).text
    assert "Guardar cambios" not in otro_tecnico.get(url).text
    assert gestionar(otro_tecnico, url).status_code == 403
    assert gestionar(empleado, url).status_code == 403


def test_no_se_puede_quitar_una_incidencia_a_otro_tecnico(empleado, tecnico, otro_tecnico):
    url = crear_incidencia(empleado)
    assert empleado.post(f"{url}/quedarmela").status_code == 403
    tecnico.post(f"{url}/quedarmela")
    respuesta = otro_tecnico.post(f"{url}/quedarmela", follow_redirects=True)
    assert "ya tiene técnico" in respuesta.text


def test_el_tecnico_asignado_puede_poner_cualquier_estado(app, empleado, tecnico):
    url = crear_incidencia(empleado)
    tecnico.post(f"{url}/quedarmela")
    marta = id_de_usuario(app, "Marta")
    for estado, texto in [
        ("cerrada", "cierra la incidencia"),
        ("en_curso", "pone la incidencia en curso"),
        ("resuelta", "marca la incidencia como resuelta"),
        ("abierta", "vuelve a abrir la incidencia"),
    ]:
        assert texto in gestionar(tecnico, url, estado=estado, tecnico_id=marta).text


def test_estado_y_tecnico_se_guardan_a_la_vez(app, empleado, tecnico, otro_tecnico):
    url = crear_incidencia(empleado)
    tecnico.post(f"{url}/quedarmela")
    pagina = gestionar(tecnico, url, estado="en_curso", tecnico_id=id_de_usuario(app, "Pablo")).text
    assert "Pablo está trabajando en ella" in pagina
    assert "Guardar cambios" not in pagina
    assert "Guardar cambios" in otro_tecnico.get(url).text


def test_en_curso_necesita_tecnico(empleado, admin):
    url = crear_incidencia(empleado)
    assert "Asigna un técnico para ponerla en curso" in gestionar(admin, url, estado="en_curso").text
    assert "pone la incidencia en curso" not in admin.get(url).text


def test_gestionar_con_datos_no_validos(empleado, admin):
    url = crear_incidencia(empleado)
    assert gestionar(admin, url, estado="inventado").status_code == 400
    assert gestionar(admin, url, impacto=9).status_code == 400
    assert "No has cambiado nada" in gestionar(admin, url).text


def test_corregir_la_prioridad(empleado, admin):
    url = crear_incidencia(empleado, impacto=1, urgencia=1)
    pagina = gestionar(admin, url, impacto=3, urgencia=2).text
    assert "cambia la prioridad: impacto bajo, urgencia media" in pagina


def test_el_empleado_confirma_o_reabre(app, empleado, tecnico):
    url = crear_incidencia(empleado)
    assert empleado.post(f"{url}/responder", data={"respuesta": "cerrar"}).status_code == 403

    tecnico.post(f"{url}/quedarmela")
    marta = id_de_usuario(app, "Marta")
    gestionar(tecnico, url, estado="resuelta", tecnico_id=marta)
    empleado.post(f"{url}/responder", data={"respuesta": "reabrir"})
    assert "vuelve a abrir la incidencia" in empleado.get(url).text

    gestionar(tecnico, url, estado="resuelta", tecnico_id=marta)
    empleado.post(f"{url}/responder", data={"respuesta": "cerrar"})
    assert "confirma que está resuelta" in empleado.get(url).text


def test_fecha_de_resolucion(app, empleado, tecnico):
    def resuelta_en():
        with app.app_context():
            return get_db().execute("SELECT resuelta_en FROM incidencias").fetchone()["resuelta_en"]

    url = crear_incidencia(empleado)
    tecnico.post(f"{url}/quedarmela")
    marta = id_de_usuario(app, "Marta")
    gestionar(tecnico, url, estado="resuelta", tecnico_id=marta)
    fecha = resuelta_en()
    assert fecha is not None
    gestionar(tecnico, url, estado="cerrada", tecnico_id=marta)
    assert resuelta_en() == fecha
    gestionar(tecnico, url, estado="abierta", tecnico_id=marta)
    assert resuelta_en() is None


def test_linea_temporal_en_orden(app, empleado, tecnico, otro_tecnico):
    url = crear_incidencia(empleado)
    tecnico.post(f"{url}/quedarmela")
    tecnico.post(f"{url}/comentar", data={"texto": "¿Está encendida?"})
    empleado.post(f"{url}/comentar", data={"texto": "<b>Sí</b>"})
    empleado.post(f"{url}/comentar", data={"texto": "   "})
    gestionar(tecnico, url, estado="en_curso", tecnico_id=id_de_usuario(app, "Pablo"))

    pagina = empleado.get(url).text
    pasos = [
        "crea la incidencia",
        "se queda la incidencia",
        "¿Está encendida?",
        "&lt;b&gt;Sí&lt;/b&gt;",
        "pone la incidencia en curso",
        "asigna la incidencia a Pablo",
    ]
    posiciones = [pagina.index(paso) for paso in pasos]
    assert posiciones == sorted(posiciones)
    assert pagina.count("comenta la incidencia") == 2


def test_la_ayuda_explica_el_siguiente_paso(app, empleado, tecnico, admin):
    url = crear_incidencia(empleado)
    assert "pendiente de que se le asigne un técnico" in empleado.get(url).text
    assert "Puedes quedártela" in tecnico.get(url).text
    assert "Asígnala a un técnico" in admin.get(url).text

    tecnico.post(f"{url}/quedarmela")
    marta = id_de_usuario(app, "Marta")
    assert "Ponla en curso cuando empieces" in tecnico.get(url).text
    assert "La tiene Marta" in empleado.get(url).text

    gestionar(tecnico, url, estado="en_curso", tecnico_id=marta)
    assert "Marta está trabajando en ella" in empleado.get(url).text
    gestionar(tecnico, url, estado="resuelta", tecnico_id=marta)
    assert "Comprueba si está arreglado" in empleado.get(url).text
    assert "Falta que Ana confirme" in tecnico.get(url).text


def test_no_se_comenta_en_incidencias_de_otros(empleado, tecnico):
    url = crear_incidencia(tecnico)
    assert empleado.post(f"{url}/comentar", data={"texto": "Hola"}).status_code == 403

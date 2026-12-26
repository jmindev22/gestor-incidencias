import pytest

from gestor.db import get_db

CUENTA = {"nombre": "Luis", "email": "luis@example.com", "rol": "tecnico", "password": "temporal-123"}
CAMBIO = {"actual": "temporal-123", "nueva": "clave-de-luis", "repetida": "clave-de-luis"}


def id_de_usuario(app, nombre):
    with app.app_context():
        return get_db().execute("SELECT id FROM usuarios WHERE nombre = %s", (nombre,)).fetchone()["id"]


def editar(admin, usuario_id, rol, activo="si"):
    datos = {"rol": rol, "activo": activo}
    return admin.post(f"/usuarios/{usuario_id}/editar", data=datos, follow_redirects=True)


def test_solo_entra_el_administrador(empleado, tecnico, admin):
    for cliente in (empleado, tecnico):
        assert cliente.get("/usuarios/").status_code == 403
        assert cliente.post("/usuarios/nuevo", data=CUENTA).status_code == 403
        assert cliente.post("/usuarios/1/editar", data={"rol": "admin", "activo": "si"}).status_code == 403
    assert "ana@example.com" in admin.get("/usuarios/").text


def test_cuenta_nueva_con_contraseña_temporal(app, admin):
    assert "Cuenta creada" in admin.post("/usuarios/nuevo", data=CUENTA, follow_redirects=True).text

    luis = app.test_client()
    luis.post("/login", data=CUENTA)
    assert luis.get("/incidencias/").location == "/cambiar-password"
    assert "Contraseña cambiada" in luis.post("/cambiar-password", data=CAMBIO, follow_redirects=True).text
    assert "Luis (técnico)" in luis.get("/incidencias/").text

    luis.post("/logout")
    assert "incorrectos" in luis.post("/login", data=CUENTA).text


@pytest.mark.parametrize(
    "cambios, mensaje",
    [
        ({"actual": "otra-clave"}, "actual no es correcta"),
        ({"nueva": "corta", "repetida": "corta"}, "al menos 8 caracteres"),
        ({"repetida": "clave-distinta"}, "no coinciden"),
        ({"nueva": "temporal-123", "repetida": "temporal-123"}, "tiene que ser distinta"),
    ],
)
def test_cambio_de_contraseña_no_valido(app, admin, cambios, mensaje):
    admin.post("/usuarios/nuevo", data=CUENTA)
    luis = app.test_client()
    luis.post("/login", data=CUENTA)
    assert mensaje in luis.post("/cambiar-password", data=CAMBIO | cambios).text
    assert luis.get("/").location == "/cambiar-password"


def test_no_se_crea_una_cuenta_no_valida(admin):
    assert admin.post("/usuarios/nuevo", data=CUENTA | {"rol": "jefe"}).status_code == 400
    assert "al menos 8" in admin.post("/usuarios/nuevo", data=CUENTA | {"password": "corta"}).text
    admin.post("/usuarios/nuevo", data=CUENTA)
    assert "Ya existe una cuenta" in admin.post("/usuarios/nuevo", data=CUENTA).text


def test_cambiar_el_rol(app, empleado, admin):
    ana = id_de_usuario(app, "Ana")
    assert "Cuenta de Ana actualizada" in editar(admin, ana, "tecnico").text
    assert "Ana (técnico)" in empleado.get("/").text
    assert editar(admin, ana, "jefe").status_code == 400
    assert editar(admin, 999, "tecnico").status_code == 404


def test_una_cuenta_desactivada_no_puede_entrar(app, empleado, admin):
    editar(admin, id_de_usuario(app, "Ana"), "empleado", "no")
    assert empleado.get("/").location == "/login"
    datos = {"email": "ana@example.com", "password": "clave-de-ana"}
    assert "está desactivada" in empleado.post("/login", data=datos).text

    editar(admin, id_de_usuario(app, "Ana"), "empleado")
    assert empleado.post("/login", data=datos).location == "/"


def test_el_administrador_no_puede_cambiarse_a_si_mismo(app, admin):
    elena = id_de_usuario(app, "Elena")
    assert "No puedes cambiar tu propio rol" in editar(admin, elena, "empleado").text
    assert "No puedes cambiar tu propio rol" in editar(admin, elena, "admin", "no").text
    assert "Elena (administrador)" in admin.get("/usuarios/").text


def test_no_se_asigna_a_un_tecnico_desactivado(app, empleado, tecnico, otro_tecnico, admin):
    marta, pablo = id_de_usuario(app, "Marta"), id_de_usuario(app, "Pablo")
    datos = {"titulo": "No imprime", "descripcion": "No responde", "impacto": 2, "urgencia": 2}
    url = empleado.post("/incidencias/nueva", data=datos).location
    tecnico.post(f"{url}/quedarmela")
    resuelta = {"estado": "resuelta", "impacto": 2, "urgencia": 2, "tecnico_id": marta}
    tecnico.post(f"{url}/gestionar", data=resuelta)
    editar(admin, marta, "tecnico", "no")
    editar(admin, pablo, "tecnico", "no")

    cambio = {"estado": "abierta", "impacto": 1, "urgencia": 1}
    assert admin.post(f"{url}/gestionar", data=cambio | {"tecnico_id": pablo}).status_code == 400
    admin.post(f"{url}/gestionar", data=cambio | {"tecnico_id": marta})
    pagina = admin.get(url).text
    assert "Marta (desactivado)" in pagina
    assert "impacto alto, urgencia alta" in pagina
    assert "Pablo" not in pagina


def test_un_registro_necesita_aprobacion(app, admin):
    sara = app.test_client()
    datos = {"nombre": "Sara", "email": "sara@example.com", "password": "clave-de-sara"}
    assert "cuando un administrador la apruebe" in sara.post("/registro", data=datos, follow_redirects=True).text
    assert "tiene que aprobar tu cuenta" in sara.post("/login", data=datos).text
    assert sara.get("/").location == "/login"
    assert "1 pendiente" in admin.get("/").text

    editar(admin, id_de_usuario(app, "Sara"), "empleado")
    assert "1 pendiente" not in admin.get("/").text
    assert sara.post("/login", data=datos).location == "/"


def test_rechazar_un_registro(app, admin):
    sara = app.test_client()
    datos = {"nombre": "Sara", "email": "sara@example.com", "password": "clave-de-sara"}
    sara.post("/registro", data=datos)
    editar(admin, id_de_usuario(app, "Sara"), "empleado", "no")
    assert "está desactivada" in sara.post("/login", data=datos).text
    assert "1 pendiente" not in admin.get("/").text


def test_eliminar_una_cuenta_sin_actividad(app, admin, empleado):
    respuesta = admin.post(f"/usuarios/{id_de_usuario(app, 'Ana')}/eliminar", follow_redirects=True)
    assert "Cuenta de Ana eliminada" in respuesta.text
    assert "ana@example.com" not in respuesta.text
    assert empleado.get("/").location == "/login"
    assert admin.post("/usuarios/999/eliminar").status_code == 404


def test_no_se_elimina_una_cuenta_con_actividad(app, admin, empleado):
    datos = {"titulo": "No imprime", "descripcion": "No responde", "impacto": 2, "urgencia": 2}
    url = empleado.post("/incidencias/nueva", data=datos).location
    respuesta = admin.post(f"/usuarios/{id_de_usuario(app, 'Ana')}/eliminar", follow_redirects=True)
    assert "Desactívala" in respuesta.text
    assert "ana@example.com" in respuesta.text
    assert empleado.get(url).status_code == 200


def test_quien_no_puede_eliminar(app, admin, tecnico):
    elena = id_de_usuario(app, "Elena")
    assert tecnico.post(f"/usuarios/{elena}/eliminar").status_code == 403
    respuesta = admin.post(f"/usuarios/{elena}/eliminar", follow_redirects=True)
    assert "No puedes eliminar tu propia cuenta" in respuesta.text


@pytest.fixture
def en_curso(app, empleado, tecnico):
    """Incidencia que tiene Marta en curso."""
    datos = {"titulo": "No imprime", "descripcion": "No responde", "impacto": 2, "urgencia": 2}
    url = empleado.post("/incidencias/nueva", data=datos).location
    tecnico.post(f"{url}/quedarmela")
    cambios = {"estado": "en_curso", "impacto": 2, "urgencia": 2, "tecnico_id": id_de_usuario(app, "Marta")}
    tecnico.post(f"{url}/gestionar", data=cambios)
    return url


def test_al_desactivar_un_tecnico_se_reparten_sus_incidencias(app, admin, tecnico, otro_tecnico, en_curso):
    marta, pablo = id_de_usuario(app, "Marta"), id_de_usuario(app, "Pablo")
    assert "todavía tiene 1 sin resolver" in editar(admin, marta, "tecnico", "no").text
    assert tecnico.get("/").status_code == 200

    admin.post(f"/usuarios/{marta}/editar", data={"rol": "tecnico", "activo": "no", "pasar_a": pablo})
    assert tecnico.get("/").location == "/login"
    pagina = admin.get(en_curso).text
    assert "asigna la incidencia a Pablo" in pagina
    assert "Pablo está trabajando en ella" in pagina


def test_repartir_sin_elegir_a_nadie(app, admin, en_curso):
    marta = id_de_usuario(app, "Marta")
    admin.post(f"/usuarios/{marta}/editar", data={"rol": "empleado", "activo": "si", "pasar_a": ""})
    pagina = admin.get(en_curso).text
    assert "abierta y sin técnico" in pagina
    assert "Asígnala a un técnico" in pagina


def test_repartir_a_quien_no_es_tecnico(app, admin, tecnico, en_curso):
    datos = {"rol": "tecnico", "activo": "no", "pasar_a": id_de_usuario(app, "Ana")}
    assert admin.post(f"/usuarios/{id_de_usuario(app, 'Marta')}/editar", data=datos).status_code == 400
    assert tecnico.get("/").status_code == 200

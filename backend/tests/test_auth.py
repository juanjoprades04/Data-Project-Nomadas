"""Tests del login: entrar, salir, quién soy y el registro de último login."""

import pytest

from app.seguridad import cifrar
from app.sesion import COOKIE

CLAVE = "contraseña de prueba"


def _con_contraseña(conn, *, miembro_email=None, profe_codigo=None):
    """Crea la cuenta con contraseña directamente (activar con el enlace se prueba aparte)."""
    if miembro_email:
        sql = "INSERT INTO privado.acceso (miembro_id, password_hash) "
        sql += "SELECT id, %s FROM miembro_equipo WHERE email = %s"
        conn.execute(sql, (cifrar(CLAVE), miembro_email))
    else:
        sql = "INSERT INTO privado.acceso (profe_id, password_hash) "
        sql += "SELECT id, %s FROM profe WHERE codigo = %s"
        conn.execute(sql, (cifrar(CLAVE), profe_codigo))


@pytest.fixture
def admin(client, conn):
    _con_contraseña(conn, miembro_email="admin@example.com")
    return client


def _login(client, email, password=CLAVE):
    return client.post("/auth/login", json={"email": email, "password": password})


def test_sin_sesion_yo_da_401(client):
    assert client.get("/auth/yo").status_code == 401


def test_entrar_deja_la_cookie_y_dice_quien_eres(admin):
    r = _login(admin, " Admin@Example.com ")
    assert r.status_code == 200
    assert r.json()["email"] == "admin@example.com"
    assert (r.json()["tipo"], r.json()["rol"]) == ("equipo", "admin")
    cookie = r.headers["set-cookie"]
    assert cookie.startswith(f"{COOKIE}=") and "HttpOnly" in cookie and "SameSite=lax" in cookie
    assert admin.get("/auth/yo").json() == r.json()


def test_contraseña_mala_o_email_desconocido_dan_el_mismo_error(admin):
    malo = _login(admin, "admin@example.com", "otra")
    desconocido = _login(admin, "nadie@example.com")
    assert malo.status_code == desconocido.status_code == 401
    assert malo.json() == desconocido.json()


def test_sin_contraseña_elegida_no_se_entra(client):
    # Invitada pero sin activar: la cuenta existe y aún no tiene contraseña.
    admin_id = next(m["id"] for m in client.get("/equipo").json() if m["rol"] == "admin")
    client.post(f"/equipo/{admin_id}/invitacion")
    assert _login(client, "admin@example.com", "").status_code == 401


def test_salir_cierra_la_sesion(admin):
    _login(admin, "admin@example.com")
    assert admin.post("/auth/logout").status_code == 204
    assert admin.get("/auth/yo").status_code == 401


def test_la_cookie_robada_no_vale_tras_salir(admin):
    codigo = _login(admin, "admin@example.com").cookies[COOKIE]
    admin.post("/auth/logout")
    admin.cookies.set(COOKIE, codigo)
    assert admin.get("/auth/yo").status_code == 401


def test_desactivada_ya_no_entra_ni_sigue_dentro(admin):
    _login(admin, "admin@example.com")
    otra = admin.post("/equipo", json={"nombre": "Ana", "email": "ana@example.com", "rol": "admin"})
    admin.patch("/equipo/" + admin.get("/auth/yo").json()["id"], json={"activo": False})
    assert otra.status_code == 201
    assert admin.get("/auth/yo").status_code == 401
    assert _login(admin, "admin@example.com").status_code == 401


def test_una_profe_entra_con_el_email_de_sus_datos_personales(client, conn):
    _con_contraseña(conn, profe_codigo="P0005")  # Lucía Martín
    r = _login(client, "lucia.martin@example.com")
    assert r.status_code == 200
    assert (r.json()["tipo"], r.json()["rol"], r.json()["nombre"]) == (
        "profe",
        "profe",
        "Lucía Martín",
    )


def test_entrar_apunta_el_ultimo_login(admin):
    _login(admin, "admin@example.com")
    yo = next(m for m in admin.get("/equipo").json() if m["email"] == "admin@example.com")
    assert yo["estado_acceso"] == "activa"
    assert yo["ultimo_login"] is not None and yo["ultima_actividad"] is not None


def _invitar_admin(client):
    admin_id = next(m["id"] for m in client.get("/equipo").json() if m["rol"] == "admin")
    enlace = client.post(f"/equipo/{admin_id}/invitacion").json()["enlace"]
    return enlace.split("codigo=")[1]


def _activar(client, codigo, password=CLAVE):
    return client.post("/auth/activar", json={"codigo": codigo, "password": password})


def test_activar_elige_la_contraseña_y_entra(client):
    r = _activar(client, _invitar_admin(client))
    assert r.status_code == 200 and r.json()["rol"] == "admin"
    assert client.get("/auth/yo").status_code == 200
    client.post("/auth/logout")
    assert _login(client, "admin@example.com").status_code == 200


def test_el_enlace_solo_sirve_una_vez(client):
    codigo = _invitar_admin(client)
    _activar(client, codigo)
    r = _activar(client, codigo, "otra contraseña larga")
    assert r.status_code == 422 and "pide uno nuevo" in r.json()["detail"]


def test_un_enlace_caducado_o_inventado_no_sirve(client, conn):
    codigo = _invitar_admin(client)
    conn.execute("UPDATE privado.invitacion SET caduca_en = now() - interval '1 minute'")
    assert _activar(client, codigo).status_code == 422
    assert _activar(client, "codigo-inventado").status_code == 422


def test_contraseña_demasiado_corta(client):
    assert _activar(client, _invitar_admin(client), "corta").status_code == 422


def test_cambiar_de_contraseña_cierra_las_otras_sesiones(admin):
    vieja = _login(admin, "admin@example.com").cookies[COOKIE]
    _activar(admin, _invitar_admin(admin), "la nueva contraseña")
    assert _login(admin, "admin@example.com").status_code == 401  # la antigua ya no vale
    admin.cookies.set(COOKIE, vieja)
    assert admin.get("/auth/yo").status_code == 401

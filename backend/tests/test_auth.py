"""Tests del login de verdad (sin atajos): activar, entrar, salir, quién soy y último login.

Usan el cliente `anonimo`: la sesión sale de la cookie, como en el navegador.
"""

import pytest
from fastapi.testclient import TestClient

from app.cuentas import invitar
from app.main import app
from app.seguridad import cifrar
from app.sesion import COOKIE, usuario_opcional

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
def admin(anonimo, conn):
    _con_contraseña(conn, miembro_email="admin@example.com")
    return anonimo


def _login(client, email, password=CLAVE):
    return client.post("/auth/login", json={"email": email, "password": password})


def test_sin_sesion_yo_da_401(anonimo):
    assert anonimo.get("/auth/yo").status_code == 401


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


def test_sin_contraseña_elegida_no_se_entra(anonimo, conn):
    # Invitada pero sin activar: la cuenta existe y aún no tiene contraseña.
    _invitar_admin(conn)
    assert _login(anonimo, "admin@example.com", "").status_code == 401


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


def test_una_profe_entra_con_el_email_de_sus_datos_personales(anonimo, conn):
    _con_contraseña(conn, profe_codigo="P0005")  # Lucía Martín
    r = _login(anonimo, "lucia.martin@example.com")
    assert r.status_code == 200
    assert (r.json()["tipo"], r.json()["rol"], r.json()["nombre"]) == (
        "profe",
        "profe",
        "Lucía Martín",
    )


def test_el_derecho_al_olvido_borra_su_cuenta_y_la_echa(admin, conn):
    _con_contraseña(conn, profe_codigo="P0005")  # Lucía Martín
    lucia = TestClient(app)  # su navegador, con su propia cookie
    assert _login(lucia, "lucia.martin@example.com").status_code == 200
    profe_id = lucia.get("/auth/yo").json()["id"]

    _login(admin, "admin@example.com")
    assert admin.delete(f"/profes/{profe_id}/datos-personales").status_code == 204
    assert lucia.get("/auth/yo").status_code == 401  # su sesión ya no vale
    cuenta = conn.execute("SELECT 1 FROM privado.acceso WHERE profe_id = %s", (profe_id,))
    assert cuenta.fetchone() is None  # ni la contraseña cifrada ni cuándo entró


def test_entrar_apunta_el_ultimo_login(admin):
    _login(admin, "admin@example.com")
    yo = next(m for m in admin.get("/equipo").json() if m["email"] == "admin@example.com")
    assert yo["estado_acceso"] == "activa"
    assert yo["ultimo_login"] is not None and yo["ultima_actividad"] is not None


def _invitar_admin(conn):
    admin = conn.execute("SELECT id FROM miembro_equipo WHERE rol = 'admin'").fetchone()
    return invitar(conn, miembro_id=admin["id"])["enlace"].split("codigo=")[1]


def _activar(client, codigo, password=CLAVE):
    return client.post("/auth/activar", json={"codigo": codigo, "password": password})


def test_activar_elige_la_contraseña_y_entra(anonimo, conn):
    r = _activar(anonimo, _invitar_admin(conn))
    assert r.status_code == 200 and r.json()["rol"] == "admin"
    assert anonimo.get("/auth/yo").status_code == 200
    anonimo.post("/auth/logout")
    assert _login(anonimo, "admin@example.com").status_code == 200


def test_el_enlace_solo_sirve_una_vez(anonimo, conn):
    codigo = _invitar_admin(conn)
    _activar(anonimo, codigo)
    r = _activar(anonimo, codigo, "otra contraseña larga")
    assert r.status_code == 422 and "pide uno nuevo" in r.json()["detail"]


def test_un_enlace_caducado_o_inventado_no_sirve(anonimo, conn):
    codigo = _invitar_admin(conn)
    conn.execute("UPDATE privado.invitacion SET caduca_en = now() - interval '1 minute'")
    assert _activar(anonimo, codigo).status_code == 422
    assert _activar(anonimo, "codigo-inventado").status_code == 422


def test_contraseña_demasiado_corta(anonimo, conn):
    assert _activar(anonimo, _invitar_admin(conn), "corta").status_code == 422


def test_cambiar_de_contraseña_cierra_las_otras_sesiones(admin, conn):
    vieja = _login(admin, "admin@example.com").cookies[COOKIE]
    _activar(admin, _invitar_admin(conn), "la nueva contraseña")
    assert _login(admin, "admin@example.com").status_code == 401  # la antigua ya no vale
    admin.cookies.set(COOKIE, vieja)
    assert admin.get("/auth/yo").status_code == 401


def test_reactivar_no_resucita_las_sesiones_viejas(admin, conn):
    vieja = _login(admin, "admin@example.com").cookies[COOKIE]
    yo = admin.get("/auth/yo").json()["id"]
    admin.post("/equipo", json={"nombre": "Ana", "email": "ana@example.com", "rol": "admin"})
    admin.patch(f"/equipo/{yo}", json={"activo": False})
    conn.execute("UPDATE miembro_equipo SET activo = true WHERE id = %s", (yo,))
    admin.cookies.set(COOKIE, vieja)
    assert admin.get("/auth/yo").status_code == 401  # tiene que volver a entrar


def _profe_que_entra(anonimo, conn):
    _con_contraseña(conn, profe_codigo="P0005")  # Lucía Martín
    _login(anonimo, "lucia.martin@example.com")
    return conn.execute("SELECT id FROM profe WHERE codigo = 'P0005'").fetchone()["id"]


def test_una_profe_que_abandona_deja_de_entrar(anonimo, conn, como):
    lucia = _profe_que_entra(anonimo, conn)
    cookie = anonimo.cookies[COOKIE]
    admin = como("admin")
    assert admin.patch(f"/profes/{lucia}", json={"estado": "abandono"}).status_code == 200
    assert admin.post(f"/profes/{lucia}/invitacion").status_code == 422
    app.dependency_overrides.pop(usuario_opcional)  # vuelve a ser el navegador de Lucía
    anonimo.cookies.set(COOKIE, cookie)
    assert anonimo.get("/auth/yo").status_code == 401
    assert _login(anonimo, "lucia.martin@example.com").status_code == 401


def test_una_profe_finalizada_sigue_entrando(anonimo, conn):
    lucia = _profe_que_entra(anonimo, conn)
    conn.execute("UPDATE profe SET estado = 'finalizada' WHERE id = %s", (lucia,))
    assert anonimo.get("/auth/yo").status_code == 200
    assert _login(anonimo, "lucia.martin@example.com").status_code == 200

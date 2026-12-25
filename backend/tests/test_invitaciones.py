"""Tests de las invitaciones: el enlace con el que alguien activa su cuenta."""

from datetime import UTC, datetime, timedelta

import pytest

from app.invitar import enlace_para
from app.seguridad import resumen

NADIE = "00000000-0000-0000-0000-000000000000"


def _admin_id(client):
    return next(m["id"] for m in client.get("/equipo").json() if m["email"] == "admin@example.com")


def _profe_id(client, codigo):
    return next(p["id"] for p in client.get("/profes").json() if p["codigo"] == codigo)


def _codigo(enlace):
    assert enlace.startswith("/#/activar?codigo=")
    return enlace.split("codigo=")[1]


def _invitaciones_sin_usar(conn, codigo):
    return conn.execute(
        """
        SELECT i.codigo_hash FROM privado.invitacion i
        WHERE i.usada_en IS NULL AND i.acceso_id =
            (SELECT acceso_id FROM privado.invitacion WHERE codigo_hash = %s)
        """,
        (resumen(codigo),),
    ).fetchall()


def test_invitar_a_alguien_del_equipo(client, conn):
    r = client.post(f"/equipo/{_admin_id(client)}/invitacion")
    assert r.status_code == 201
    codigo = _codigo(r.json()["enlace"])
    caduca = datetime.fromisoformat(r.json()["caduca_en"])
    assert timedelta(days=6) < caduca - datetime.now(UTC) <= timedelta(days=7)
    # En la base de datos está el resumen, nunca el código.
    assert _invitaciones_sin_usar(conn, codigo) == [{"codigo_hash": resumen(codigo)}]


def test_volver_a_invitar_invalida_el_enlace_anterior(client, conn):
    url = f"/equipo/{_admin_id(client)}/invitacion"
    primero = _codigo(client.post(url).json()["enlace"])
    segundo = _codigo(client.post(url).json()["enlace"])
    assert primero != segundo
    assert _invitaciones_sin_usar(conn, segundo) == [{"codigo_hash": resumen(segundo)}]


def test_no_se_invita_a_quien_esta_desactivada(client):
    ana = client.post("/equipo", json={"nombre": "Ana", "email": "ana@example.com"}).json()
    client.patch(f"/equipo/{ana['id']}", json={"activo": False})
    r = client.post(f"/equipo/{ana['id']}/invitacion")
    assert r.status_code == 422 and "desactivada" in r.json()["detail"]


def test_invitar_a_una_profe_con_email(client):
    r = client.post(f"/profes/{_profe_id(client, 'P0005')}/invitacion")  # Lucía, con email
    assert r.status_code == 201
    _codigo(r.json()["enlace"])


def test_una_profe_sin_email_no_se_puede_invitar(client):
    profe = _profe_id(client, "P0005")
    client.patch(f"/profes/{profe}/datos-personales", json={"email": None})
    r = client.post(f"/profes/{profe}/invitacion")
    assert r.status_code == 422 and "email" in r.json()["detail"]


@pytest.mark.parametrize("ruta", ["/equipo/{}/invitacion", "/profes/{}/invitacion"])
def test_invitar_a_quien_no_existe(client, ruta):
    assert client.post(ruta.format(NADIE)).status_code == 404


def test_comando_de_terminal_para_la_primera_administradora(conn, monkeypatch):
    monkeypatch.setenv("URL_FRONT", "http://localhost:3000/")
    texto = enlace_para(conn, " Admin@Example.com ")
    assert "http://localhost:3000/#/activar?codigo=" in texto
    with pytest.raises(ValueError, match="no es de nadie"):
        enlace_para(conn, "nadie@example.com")


def _acceso(fila):
    return fila["estado_acceso"], fila["ultimo_login"], fila["ultima_actividad"]


def test_el_equipo_muestra_quien_esta_invitada(client, conn):
    admin = _admin_id(client)
    yo = next(m for m in client.get("/equipo").json() if m["id"] == admin)
    assert _acceso(yo) == ("sin_invitar", None, None)

    client.post(f"/equipo/{admin}/invitacion")
    yo = next(m for m in client.get("/equipo").json() if m["id"] == admin)
    assert _acceso(yo) == ("invitada", None, None)

    conn.execute("UPDATE privado.invitacion SET caduca_en = now() - interval '1 day'")
    yo = next(m for m in client.get("/equipo").json() if m["id"] == admin)
    assert yo["estado_acceso"] == "invitacion_caducada"


def test_la_lista_y_la_ficha_de_profes_muestran_su_acceso(client):
    lucia = _profe_id(client, "P0005")
    assert all(p["estado_acceso"] == "sin_invitar" for p in client.get("/profes").json())

    client.post(f"/profes/{lucia}/invitacion")
    en_lista = next(p for p in client.get("/profes").json() if p["id"] == lucia)
    assert _acceso(en_lista) == ("invitada", None, None)
    assert _acceso(client.get(f"/profes/{lucia}").json()) == ("invitada", None, None)

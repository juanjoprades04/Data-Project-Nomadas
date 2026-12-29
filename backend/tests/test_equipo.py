"""Tests del equipo: listar, dar de alta, editar, desactivar y la última administradora."""

import pytest

NADIE = "00000000-0000-0000-0000-000000000000"


@pytest.fixture
def admin(client):
    """Una segunda administradora (la primera, admin@example.com, viene en el seed)."""
    r = client.post("/equipo", json={"nombre": "Ana", "email": "Ana@Example.com", "rol": "admin"})
    assert r.status_code == 201
    return r.json()


def test_alta_guarda_el_email_en_minusculas_y_sin_invitar(admin):
    assert admin["email"] == "ana@example.com"
    assert admin["activo"] is True
    assert (admin["estado_acceso"], admin["ultimo_login"]) == ("sin_invitar", None)
    assert "password_hash" not in admin


def test_listar_y_filtrar(client, admin):
    emails = {m["email"] for m in client.get("/equipo").json()}
    assert {"orientadora@example.com", "ana@example.com"} <= emails
    client.post("/equipo", json={"nombre": "Ex", "email": "ex@example.com"})
    ex = next(m for m in client.get("/equipo").json() if m["email"] == "ex@example.com")
    client.patch(f"/equipo/{ex['id']}", json={"activo": False})
    assert all(m["activo"] for m in client.get("/equipo", params={"activo": True}).json())


def test_editar(client, admin):
    r = client.patch(f"/equipo/{admin['id']}", json={"nombre": "Ana López"})
    assert r.status_code == 200 and r.json()["nombre"] == "Ana López"


def test_email_repetido_o_no_valido(client, admin):
    repetido = client.post("/equipo", json={"nombre": "X", "email": "ANA@example.com"})
    assert repetido.status_code == 409
    assert client.post("/equipo", json={"nombre": "X", "email": "sin-arroba"}).status_code == 422


def test_el_seed_trae_la_primera_administradora(client):
    admins = [m for m in client.get("/equipo").json() if m["rol"] == "admin"]
    assert [a["email"] for a in admins] == ["admin@example.com"]


def test_no_se_puede_quitar_la_ultima_administradora(client):
    unica = next(m for m in client.get("/equipo").json() if m["rol"] == "admin")
    r = client.patch(f"/equipo/{unica['id']}", json={"activo": False})
    assert r.status_code == 422 and "única administradora" in r.json()["detail"]
    assert client.patch(f"/equipo/{unica['id']}", json={"rol": "orientadora"}).status_code == 422


def test_con_otra_administradora_si_se_puede(client, admin):
    r = client.patch(f"/equipo/{admin['id']}", json={"activo": False})
    assert r.status_code == 200 and r.json()["activo"] is False


def test_inexistente_da_404(client):
    assert client.patch(f"/equipo/{NADIE}", json={"nombre": "X"}).status_code == 404

"""Tests de los datos personales: ver, crear, editar y derecho al olvido."""

import pytest

NADIE = "00000000-0000-0000-0000-000000000000"


def _profe_id(client, codigo):
    return next(p["id"] for p in client.get("/profes").json() if p["codigo"] == codigo)


@pytest.fixture
def lucia(client):
    """P0005 tiene datos en el seed: Lucía Martín."""
    return f"/profes/{_profe_id(client, 'P0005')}/datos-personales"


def test_ver_los_del_seed(client, lucia):
    datos = client.get(lucia).json()
    assert datos == {
        "nombre": "Lucía Martín",
        "email": "lucia.martin@example.com",
        "telefono": None,
        "ha_entrado": False,
    }


def test_cambiar_solo_el_telefono(client, lucia):
    r = client.patch(lucia, json={"telefono": "+353 87 123 4567"})
    assert r.status_code == 200
    assert (r.json()["nombre"], r.json()["telefono"]) == ("Lucía Martín", "+353 87 123 4567")


def test_crear_a_una_profe_nueva_con_put(client):
    creche = next(p for p in client.get("/programas").json() if p["codigo"] == "creche")
    nueva = client.post("/profes", json={"programa_id": creche["id"]}).json()["id"]
    url = f"/profes/{nueva}/datos-personales"
    assert client.get(url).json() is None
    assert client.patch(url, json={"telefono": "600 123 456"}).status_code == 404

    r = client.put(url, json={"nombre": "Marta Gil", "email": "Marta@Example.com"})
    assert r.status_code == 200 and r.json()["email"] == "marta@example.com"


def test_derecho_al_olvido_mantiene_el_seguimiento(client, lucia):
    assert client.delete(lucia).status_code == 204
    assert client.get(lucia).json() is None
    assert client.delete(lucia).status_code == 404
    # la profe y su historial siguen ahí, con su código
    ficha = client.get(lucia.removesuffix("/datos-personales")).json()
    assert ficha["codigo"] == "P0005" and ficha["eventos"]


def test_datos_no_validos(client, lucia):
    assert client.patch(lucia, json={"email": "sin-arroba"}).status_code == 422
    assert client.patch(lucia, json={"telefono": "llámame"}).status_code == 422
    assert client.patch(lucia, json={"nombre": ""}).status_code == 422


def test_email_de_otra_profe_da_409(client, lucia):
    assert client.patch(lucia, json={"email": "laura.perez@example.com"}).status_code == 409


def test_profe_inexistente_da_404(client):
    assert client.get(f"/profes/{NADIE}/datos-personales").status_code == 404

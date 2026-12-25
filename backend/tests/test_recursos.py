"""Tests del catálogo de recursos: listar (con filtros), crear, editar y borrar."""

import pytest

VIDEO = {"titulo": "Cómo pedir el Garda Vetting", "tipo": "video", "url": "https://example.com/v"}


@pytest.fixture
def primaria(client):
    """(programa_id, id del primer paso) de primaria."""
    prog = next(p for p in client.get("/programas").json() if p["codigo"] == "primaria")
    return prog["id"], prog["pasos"][0]["id"]


def test_crear_general_y_de_un_paso(client, primaria):
    programa_id, paso_id = primaria
    general = client.post("/recursos", json=VIDEO)
    assert general.status_code == 201 and general.json()["paso_id"] is None

    del_paso = client.post("/recursos", json=VIDEO | {"paso_id": paso_id}).json()
    assert [r["id"] for r in client.get("/recursos", params={"paso_id": paso_id}).json()] == [
        del_paso["id"]
    ]
    de_primaria = client.get("/recursos", params={"programa_id": programa_id}).json()
    assert [r["paso"] for r in de_primaria] == ["Papeles"]
    assert len(client.get("/recursos").json()) == 2


def test_editar_y_dejar_general(client, primaria):
    _, paso_id = primaria
    rec = client.post("/recursos", json=VIDEO | {"paso_id": paso_id}).json()
    r = client.patch(f"/recursos/{rec['id']}", json={"titulo": "Garda Vetting", "paso_id": None})
    assert (r.json()["titulo"], r.json()["paso_id"]) == ("Garda Vetting", None)


def test_borrar(client):
    rec = client.post("/recursos", json=VIDEO).json()
    assert client.delete(f"/recursos/{rec['id']}").status_code == 204
    assert client.delete(f"/recursos/{rec['id']}").status_code == 404


def test_datos_no_validos_dan_422(client):
    assert client.post("/recursos", json=VIDEO | {"tipo": "podcast"}).status_code == 422
    assert client.post("/recursos", json=VIDEO | {"url": "example.com"}).status_code == 422
    assert client.post("/recursos", json=VIDEO | {"paso_id": 99999}).status_code == 422

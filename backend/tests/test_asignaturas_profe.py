"""Tests de las asignaturas de la profe: listar, añadir (normalizada) y quitar."""

import pytest

NADIE = "00000000-0000-0000-0000-000000000000"


@pytest.fixture
def profe(client):
    """Una profe nueva de secundaria, sin asignaturas."""
    sec = next(p for p in client.get("/programas").json() if p["codigo"] == "secundaria")
    return client.post("/profes", json={"programa_id": sec["id"]}).json()["id"]


def test_anadir_listar_y_quitar(client, profe):
    url = f"/profes/{profe}/asignaturas"
    assert client.get(url).json() == []

    r = client.post(url, json={"asignatura": "  matemáticas   aplicadas "})
    assert r.status_code == 201 and r.json()["asignatura"] == "Matemáticas aplicadas"
    client.post(url, json={"asignatura": "Biología"})
    assert client.get(url).json() == ["Biología", "Matemáticas aplicadas"]

    assert client.delete(f"{url}/Matemáticas aplicadas").status_code == 204
    assert client.get(url).json() == ["Biología"]
    assert client.delete(f"{url}/Matemáticas aplicadas").status_code == 404


def test_repetida_aunque_cambien_espacios_da_409(client, profe):
    url = f"/profes/{profe}/asignaturas"
    client.post(url, json={"asignatura": "Biología"})
    assert client.post(url, json={"asignatura": " biología "}).status_code == 409


def test_vacia_o_demasiado_larga_da_422(client, profe):
    url = f"/profes/{profe}/asignaturas"
    assert client.post(url, json={"asignatura": "   "}).status_code == 422
    assert client.post(url, json={"asignatura": "x" * 101}).status_code == 422


def test_profe_inexistente_da_404(client):
    assert client.get(f"/profes/{NADIE}/asignaturas").status_code == 404
    r = client.post(f"/profes/{NADIE}/asignaturas", json={"asignatura": "Física"})
    assert r.status_code == 404

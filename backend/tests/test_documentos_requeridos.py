"""Tests de los documentos que pide cada paso: listar, añadir, cambiar y quitar."""

import pytest


@pytest.fixture
def papeles(client):
    """Id del paso "Papeles" de primaria (en el seed pide título, notas, guías y C1)."""
    primaria = next(p for p in client.get("/programas").json() if p["codigo"] == "primaria")
    return client.get(f"/programas/{primaria['id']}/pasos").json()[0]["id"]


def _tipo_id(client, codigo):
    return next(t["id"] for t in client.get("/tipos-documento").json() if t["codigo"] == codigo)


def test_listar_los_del_seed(client, papeles):
    docs = client.get(f"/pasos/{papeles}/documentos").json()
    assert {d["codigo"] for d in docs} == {"titulo", "notas", "guias_docentes", "c1_ingles"}
    assert all(d["obligatorio"] for d in docs)


def test_anadir_cambiar_y_quitar(client, papeles):
    garda = _tipo_id(client, "garda_vetting")
    url = f"/pasos/{papeles}/documentos/{garda}"

    r = client.put(url, json={"obligatorio": False})
    assert r.status_code == 200 and r.json()["obligatorio"] is False
    r = client.put(url, json={})  # por defecto, obligatorio
    assert r.json()["obligatorio"] is True
    assert len(client.get(f"/pasos/{papeles}/documentos").json()) == 5

    assert client.delete(url).status_code == 204
    assert client.delete(url).status_code == 404
    assert len(client.get(f"/pasos/{papeles}/documentos").json()) == 4


def test_tipo_inexistente_da_422(client, papeles):
    assert client.put(f"/pasos/{papeles}/documentos/9999", json={}).status_code == 422


def test_paso_inexistente_da_404(client):
    assert client.get("/pasos/99999/documentos").status_code == 404
    titulo = _tipo_id(client, "titulo")
    assert client.put(f"/pasos/99999/documentos/{titulo}", json={}).status_code == 404

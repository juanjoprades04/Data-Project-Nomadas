"""Tests de la edición de la ficha de la profe (PATCH /profes/{id})."""

import pytest


def _programa_id(client, codigo):
    return next(p["id"] for p in client.get("/programas").json() if p["codigo"] == codigo)


@pytest.fixture
def nueva(client):
    """Una profe de crèche recién dada de alta: aún sin eventos."""
    return client.post("/profes", json={"programa_id": _programa_id(client, "creche")}).json()["id"]


def test_editar_varios_campos(client, nueva):
    orientadora = client.get("/equipo").json()[0]
    r = client.patch(
        f"/profes/{nueva}",
        json={
            "fecha_alta": "2026-01-15",
            "vive_en_destino": True,
            "orientadora_id": orientadora["id"],
            "codigo": "P9001",
        },
    )
    assert r.status_code == 200
    ficha = r.json()
    assert ficha["fecha_alta"] == "2026-01-15" and ficha["vive_en_destino"] is True
    assert ficha["orientadora"] == orientadora["nombre"] and ficha["codigo"] == "P9001"

    r = client.patch(f"/profes/{nueva}", json={"orientadora_id": None})
    assert r.json()["orientadora"] is None


def test_cambiar_de_programa_sin_eventos(client, nueva):
    primaria = _programa_id(client, "primaria")
    r = client.patch(f"/profes/{nueva}", json={"programa_id": primaria})
    assert r.status_code == 200 and r.json()["programa"] == "primaria"


def test_con_eventos_no_cambia_de_programa(client, nueva):
    paso = client.get(f"/profes/{nueva}").json()["pasos"][0]["id"]
    client.post(f"/profes/{nueva}/eventos", json={"paso_id": paso, "estado": "en_curso"})
    r = client.patch(f"/profes/{nueva}", json={"programa_id": _programa_id(client, "primaria")})
    assert r.status_code == 422 and "pasos registrados" in r.json()["detail"]


def test_programa_desactivado_o_inexistente(client, nueva):
    primaria = _programa_id(client, "primaria")
    client.patch(f"/programas/{primaria}", json={"activo": False})
    assert client.patch(f"/profes/{nueva}", json={"programa_id": primaria}).status_code == 422
    assert client.patch(f"/profes/{nueva}", json={"programa_id": 9999}).status_code == 422


def test_codigo_repetido_u_orientadora_inexistente(client, nueva):
    assert client.patch(f"/profes/{nueva}", json={"codigo": "P0417"}).status_code == 409
    nadie = "00000000-0000-0000-0000-000000000000"
    assert client.patch(f"/profes/{nueva}", json={"orientadora_id": nadie}).status_code == 422


def test_sin_cambios_da_422(client, nueva):
    assert client.patch(f"/profes/{nueva}", json={}).status_code == 422

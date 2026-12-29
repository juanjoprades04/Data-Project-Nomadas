"""Tests de los eventos: registrar, historial, corrección y la regla R1."""

from datetime import date, timedelta

import pytest


@pytest.fixture
def profe(client):
    """(id, primer paso) de una profe nueva de crèche."""
    creche = next(p for p in client.get("/programas").json() if p["codigo"] == "creche")
    profe_id = client.post("/profes", json={"programa_id": creche["id"]}).json()["id"]
    return profe_id, creche["pasos"][0]["id"]


def _estado_paso(client, profe_id, paso_id):
    pasos = client.get(f"/profes/{profe_id}").json()["pasos"]
    return next(p for p in pasos if p["id"] == paso_id)


def test_registrar_con_fecha_aproximada_nota_y_quien(client, profe):
    profe_id, paso = profe
    r = client.post(
        f"/profes/{profe_id}/eventos",
        json={
            "paso_id": paso,
            "estado": "hecho",
            "fecha_real": "2026-03-01",
            "fecha_aproximada": True,
            "nota": "Nos lo dijo por teléfono",
        },
    )
    assert r.status_code == 201
    evento = client.get(f"/profes/{profe_id}/eventos").json()[0]
    assert evento["fecha_real"] == "2026-03-01" and evento["fecha_aproximada"] is True
    # Quién lo registró sale de la sesión (la administradora del seed), no del JSON.
    assert evento["registrado_por"] == "Administradora Demo" and evento["origen"] == "equipo"


def test_hecho_sin_fecha_es_hoy(client, profe):
    profe_id, paso = profe
    r = client.post(f"/profes/{profe_id}/eventos", json={"paso_id": paso, "estado": "hecho"})
    assert r.json()["fecha_real"] == date.today().isoformat()


def test_fecha_futura_da_422(client, profe):
    profe_id, paso = profe
    manana = (date.today() + timedelta(days=1)).isoformat()
    r = client.post(
        f"/profes/{profe_id}/eventos",
        json={"paso_id": paso, "estado": "hecho", "fecha_real": manana},
    )
    assert r.status_code == 422


def test_corregir_deja_el_original_y_cambia_el_estado(client, profe):
    profe_id, paso = profe
    malo = client.post(
        f"/profes/{profe_id}/eventos", json={"paso_id": paso, "estado": "hecho"}
    ).json()
    r = client.post(
        f"/profes/{profe_id}/eventos/{malo['id']}/correccion",
        json={"estado": "en_curso", "motivo": "Se marcó por error"},
    )
    assert r.status_code == 201
    assert _estado_paso(client, profe_id, paso)["estado"] == "en_curso"

    historial = client.get(f"/profes/{profe_id}/eventos").json()
    assert [e["estado"] for e in historial] == ["en_curso", "hecho"]
    assert historial[0]["nota"] == f"Corrige el evento #{malo['id']}: Se marcó por error"


def test_corregir_un_evento_de_otra_profe_da_404(client, profe):
    profe_id, paso = profe
    otro = client.get("/profes").json()[0]["id"]
    evento = client.post(
        f"/profes/{profe_id}/eventos", json={"paso_id": paso, "estado": "en_curso"}
    ).json()
    r = client.post(
        f"/profes/{otro}/eventos/{evento['id']}/correccion",
        json={"estado": "pendiente", "motivo": "Error"},
    )
    assert r.status_code == 404


def test_los_eventos_no_se_editan_ni_se_borran(client, profe):
    profe_id, paso = profe
    evento = client.post(
        f"/profes/{profe_id}/eventos", json={"paso_id": paso, "estado": "en_curso"}
    ).json()
    url = f"/profes/{profe_id}/eventos/{evento['id']}"
    r = client.patch(url, json={})
    assert r.status_code == 405 and "correccion" in r.json()["detail"]
    assert client.delete(url).status_code == 405


def test_no_se_puede_apuntar_en_nombre_de_otra(client, como, profe):
    profe_id, paso = profe
    admin_id = next(m["id"] for m in client.get("/equipo").json() if m["rol"] == "admin")
    orientadora = como("orientadora")
    # Aunque el JSON diga otra persona, cuenta quien tiene la sesión.
    datos = {"paso_id": paso, "estado": "en_curso", "registrado_por": admin_id}
    assert orientadora.post(f"/profes/{profe_id}/eventos", json=datos).status_code == 201
    evento = orientadora.get(f"/profes/{profe_id}/eventos").json()[0]
    assert evento["registrado_por"] == "Orientadora Demo"

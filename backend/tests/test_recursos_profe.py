"""Tests de los recursos de una profe: por su paso, asignados a mano con nota, y quitar."""

import pytest

NADIE = "00000000-0000-0000-0000-000000000000"


@pytest.fixture
def escena(client):
    """Una profe nueva de crèche (está en su primer paso) y dos recursos:
    uno del primer paso de crèche y otro general."""
    creche = next(p for p in client.get("/programas").json() if p["codigo"] == "creche")
    primer_paso = creche["pasos"][0]["id"]
    profe = client.post("/profes", json={"programa_id": creche["id"]}).json()["id"]
    video = {"tipo": "video", "url": "https://example.com/"}
    del_paso = client.post(
        "/recursos", json=video | {"titulo": "Bienvenida", "paso_id": primer_paso}
    ).json()["id"]
    general = client.post("/recursos", json=video | {"titulo": "Entrevistas"}).json()["id"]
    return profe, del_paso, general


def _recursos(client, profe):
    return {r["titulo"]: r for r in client.get(f"/profes/{profe}/recursos").json()}


def test_ve_los_recursos_de_su_paso(client, escena):
    profe, _, _ = escena
    assert {t: r["origen"] for t, r in _recursos(client, profe).items()} == {"Bienvenida": "paso"}


def test_asignar_con_nota_y_cambiarla(client, escena):
    profe, _, general = escena
    r = client.put(f"/profes/{profe}/recursos/{general}", json={"nota": "Antes del jueves"})
    assert r.status_code == 200
    recurso = _recursos(client, profe)["Entrevistas"]
    assert (recurso["origen"], recurso["nota"]) == ("asignado", "Antes del jueves")

    client.put(f"/profes/{profe}/recursos/{general}", json={"nota": "Mejor el viernes"})
    assert _recursos(client, profe)["Entrevistas"]["nota"] == "Mejor el viernes"


def test_el_del_paso_asignado_a_mano_sale_una_vez(client, escena):
    profe, del_paso, _ = escena
    client.put(f"/profes/{profe}/recursos/{del_paso}", json={"nota": "Este es clave"})
    recursos = client.get(f"/profes/{profe}/recursos").json()
    assert [(r["titulo"], r["origen"]) for r in recursos] == [("Bienvenida", "asignado")]


def test_quitar_asignacion(client, escena):
    profe, _, general = escena
    client.put(f"/profes/{profe}/recursos/{general}", json={})
    assert client.delete(f"/profes/{profe}/recursos/{general}").status_code == 204
    assert "Entrevistas" not in _recursos(client, profe)
    assert client.delete(f"/profes/{profe}/recursos/{general}").status_code == 404


def test_profe_o_recurso_inexistente(client, escena):
    profe, _, general = escena
    assert client.get(f"/profes/{NADIE}/recursos").status_code == 404
    assert client.put(f"/profes/{NADIE}/recursos/{general}", json={}).status_code == 404
    assert client.put(f"/profes/{profe}/recursos/99999", json={}).status_code == 422


def test_quien_asigna_sale_de_la_sesion_y_no_cambia_al_editar_la_nota(client, como, escena):
    profe, _, general = escena
    como("orientadora").put(f"/profes/{profe}/recursos/{general}", json={"nota": "Míralo"})
    como("admin").put(f"/profes/{profe}/recursos/{general}", json={"nota": "Míralo ya"})
    recurso = _recursos(client, profe)["Entrevistas"]
    assert (recurso["nota"], recurso["asignado_por"]) == ("Míralo ya", "Orientadora Demo")

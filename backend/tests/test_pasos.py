"""Tests de pasos: listar, crear, editar, reordenar y borrar."""

import pytest


@pytest.fixture
def programa(client):
    """Un programa nuevo, vacío, con tres pasos: a, b, c."""
    prog = client.post("/programas", json={"pais": "IE", "codigo": "fp", "nombre": "FP"}).json()
    for codigo in "abc":
        client.post(
            f"/programas/{prog['id']}/pasos",
            json={"codigo": codigo, "nombre": codigo.upper(), "responsable": "profe"},
        )
    return prog["id"]


def _codigos(client, programa_id):
    return [p["codigo"] for p in client.get(f"/programas/{programa_id}/pasos").json()]


def test_listar_pasos_del_seed(client):
    primaria = next(p for p in client.get("/programas").json() if p["codigo"] == "primaria")
    pasos = client.get(f"/programas/{primaria['id']}/pasos").json()
    assert [p["orden"] for p in pasos] == [1, 2, 3, 4, 5, 6]
    assert pasos[0]["codigo"] == "papeles"


def test_crear_se_anade_al_final(client, programa):
    pasos = client.get(f"/programas/{programa}/pasos").json()
    assert [(p["codigo"], p["orden"]) for p in pasos] == [("a", 1), ("b", 2), ("c", 3)]


def test_editar(client, programa):
    paso = client.get(f"/programas/{programa}/pasos").json()[0]
    r = client.patch(
        f"/pasos/{paso['id']}",
        json={"nombre": "Papeles", "responsable": "externo", "depende_de_externo": "Ministerio"},
    )
    assert r.status_code == 200
    assert (r.json()["responsable"], r.json()["depende_de_externo"]) == ("externo", "Ministerio")


def test_reordenar(client, programa):
    ids = {p["codigo"]: p["id"] for p in client.get(f"/programas/{programa}/pasos").json()}
    r = client.put(
        f"/programas/{programa}/pasos/orden", json={"pasos": [ids["c"], ids["a"], ids["b"]]}
    )
    assert r.status_code == 200
    assert _codigos(client, programa) == ["c", "a", "b"]


def test_reordenar_exige_todos_los_pasos(client, programa):
    ids = [p["id"] for p in client.get(f"/programas/{programa}/pasos").json()]
    url = f"/programas/{programa}/pasos/orden"
    assert client.put(url, json={"pasos": ids[:2]}).status_code == 422
    assert client.put(url, json={"pasos": [ids[0], ids[0], ids[1]]}).status_code == 422


def test_codigo_repetido_en_el_programa_da_409(client, programa):
    r = client.post(
        f"/programas/{programa}/pasos",
        json={"codigo": "a", "nombre": "Otra A", "responsable": "equipo"},
    )
    assert r.status_code == 409


def test_borrar_paso_sin_historial(client, programa):
    paso = client.get(f"/programas/{programa}/pasos").json()[1]
    assert client.delete(f"/pasos/{paso['id']}").status_code == 204
    assert _codigos(client, programa) == ["a", "c"]


def test_paso_con_eventos_no_se_borra(client):
    primaria = next(p for p in client.get("/programas").json() if p["codigo"] == "primaria")
    papeles = client.get(f"/programas/{primaria['id']}/pasos").json()[0]
    r = client.delete(f"/pasos/{papeles['id']}")
    assert r.status_code == 409


def test_programa_o_paso_inexistente(client):
    assert client.get("/programas/9999/pasos").status_code == 404
    assert client.patch("/pasos/99999", json={"nombre": "X"}).status_code == 404
    assert client.delete("/pasos/99999").status_code == 404

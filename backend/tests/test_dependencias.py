"""Tests de dependencias entre pasos: listar, añadir, quitar y las reglas de la base."""

import pytest


def _programa_con_pasos(client, codigo):
    prog = client.post("/programas", json={"pais": "IE", "codigo": codigo, "nombre": codigo})
    prog_id = prog.json()["id"]
    pasos = {}
    for c in "abc":
        r = client.post(
            f"/programas/{prog_id}/pasos",
            json={"codigo": c, "nombre": c.upper(), "responsable": "profe"},
        )
        pasos[c] = r.json()["id"]
    return prog_id, pasos


@pytest.fixture
def programa(client):
    """Programa nuevo con pasos a, b, c y sin dependencias."""
    return _programa_con_pasos(client, "fp")


def _requiere(client, paso, requisito):
    return client.post(f"/pasos/{paso}/dependencias", json={"requiere_paso_id": requisito})


def test_listar_dependencias_del_seed(client):
    primaria = next(p for p in client.get("/programas").json() if p["codigo"] == "primaria")
    deps = client.get(f"/programas/{primaria['id']}/dependencias").json()
    pares = {(d["paso"], d["requiere"]) for d in deps}
    # El CV requiere los papeles y no la espera del Teaching Council: van en paralelo.
    assert ("CV y formulario", "Papeles") in pares
    assert ("CV y formulario", "Espera y número") not in pares


def test_anadir_y_quitar(client, programa):
    prog_id, p = programa
    r = _requiere(client, p["b"], p["a"])
    assert r.status_code == 201
    deps = client.get(f"/programas/{prog_id}/dependencias").json()
    assert [(d["paso"], d["requiere"]) for d in deps] == [("B", "A")]

    assert client.delete(f"/pasos/{p['b']}/dependencias/{p['a']}").status_code == 204
    assert client.get(f"/programas/{prog_id}/dependencias").json() == []
    assert client.delete(f"/pasos/{p['b']}/dependencias/{p['a']}").status_code == 404


def test_repetida_da_409(client, programa):
    _, p = programa
    _requiere(client, p["b"], p["a"])
    assert _requiere(client, p["b"], p["a"]).status_code == 409


def test_circular_da_422_con_el_mensaje_de_la_base(client, programa):
    _, p = programa
    _requiere(client, p["b"], p["a"])
    _requiere(client, p["c"], p["b"])
    r = _requiere(client, p["a"], p["c"])  # a -> c -> b -> a
    assert r.status_code == 422
    assert "circular" in r.json()["detail"]


def test_consigo_mismo_da_422(client, programa):
    _, p = programa
    assert _requiere(client, p["a"], p["a"]).status_code == 422


def test_entre_programas_distintos_da_422(client, programa):
    _, p = programa
    _, otros = _programa_con_pasos(client, "otro")
    r = _requiere(client, p["a"], otros["a"])
    assert r.status_code == 422
    assert "programas distintos" in r.json()["detail"]


def test_paso_inexistente_da_422(client, programa):
    _, p = programa
    assert _requiere(client, p["a"], 99999).status_code == 422

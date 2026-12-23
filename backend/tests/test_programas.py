"""Tests de programas: listar (por país), ver, crear, editar y borrar."""


def test_listar_programas(client):
    programas = client.get("/programas").json()
    assert {p["codigo"] for p in programas} == {"creche", "primaria", "secundaria"}
    assert all(len(p["pasos"]) == 6 and p["pais"] == "IE" for p in programas)


def test_filtrar_por_pais(client):
    client.post("/paises", json={"codigo": "FI", "nombre": "Finlandia"})
    client.post("/programas", json={"pais": "FI", "codigo": "primaria", "nombre": "Primaria"})
    finlandia = client.get("/programas", params={"pais": "fi"}).json()
    assert [(p["pais"], p["codigo"]) for p in finlandia] == [("FI", "primaria")]
    assert len(client.get("/programas", params={"pais": "IE"}).json()) == 3


def test_crear_editar_y_borrar(client):
    r = client.post("/programas", json={"pais": "IE", "codigo": "fp", "nombre": "FP"})
    assert r.status_code == 201
    nuevo = r.json()
    assert nuevo["activo"] is True

    ficha = client.get(f"/programas/{nuevo['id']}").json()
    assert ficha["pasos"] == [] and ficha["profes"] == 0

    r = client.patch(f"/programas/{nuevo['id']}", json={"nombre": "Formación Profesional"})
    assert r.json()["nombre"] == "Formación Profesional"

    assert client.delete(f"/programas/{nuevo['id']}").status_code == 204
    assert client.get(f"/programas/{nuevo['id']}").status_code == 404


def test_mismo_codigo_en_el_mismo_pais_da_409(client):
    r = client.post("/programas", json={"pais": "IE", "codigo": "primaria", "nombre": "Otra"})
    assert r.status_code == 409


def test_pais_inexistente_da_422(client):
    r = client.post("/programas", json={"pais": "ZZ", "codigo": "x", "nombre": "X"})
    assert r.status_code == 422


def test_codigo_no_valido_da_422(client):
    r = client.post("/programas", json={"pais": "IE", "codigo": "Con Espacios", "nombre": "X"})
    assert r.status_code == 422


def test_programa_en_uso_no_se_borra_pero_se_desactiva(client):
    primaria = next(p for p in client.get("/programas").json() if p["codigo"] == "primaria")
    assert client.delete(f"/programas/{primaria['id']}").status_code == 409
    r = client.patch(f"/programas/{primaria['id']}", json={"activo": False})
    assert r.json()["activo"] is False
